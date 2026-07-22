from __future__ import annotations

from app.agents.base import AgentDecision, BaseAgent
from app.simulation.models import SimulationState


class PermitIntelligenceAgent(BaseAgent):
    agent_id = "permit"
    agent_name = "Permit Intelligence Agent"

    def evaluate(self, state: SimulationState) -> AgentDecision:
        context = self.emergency_context(state)
        reasons: list[str] = []
        evidence: dict[str, dict] = {}
        overall = 0.0

        ch4 = state.sensors.get("CH4-COKE-01")
        o2 = state.sensors.get("O2-VESSEL-01")

        for permit in state.permits.values():
            status = str(self.read(permit, "status", "")).upper()
            permit_type = str(self.read(permit, "permit_type", "")).upper()
            base_risk = self.number(self.read(permit, "risk_score", 0.0))
            conflicts: list[str] = []

            # Suspended permits no longer create active work exposure.
            if status == "SUSPENDED":
                risk = min(base_risk, 10.0)
            else:
                risk = base_risk

                if (
                    status == "ACTIVE"
                    and permit_type == "HOT_WORK"
                    and ch4 is not None
                    and self.number(self.read(ch4, "value", 0.0)) > 0.3
                ):
                    conflicts.append("Hot work overlaps elevated methane")

                if (
                    status == "ACTIVE"
                    and permit_type == "CONFINED_SPACE"
                    and o2 is not None
                    and self.number(self.read(o2, "value", 20.9)) < 19.5
                ):
                    conflicts.append("Confined-space oxygen below safe level")

                if status == "ACTIVE" and not bool(
                    self.read(permit, "approvals_complete", True)
                ):
                    conflicts.append("Approvals incomplete")

                if status == "ACTIVE" and self.number(
                    self.read(permit, "expires_in_seconds", 1)
                ) <= 0:
                    conflicts.append("Permit expired")

                if conflicts:
                    risk = max(risk, 85.0)

            # During automatic lockout, suspended affected permits
            # are evidence of successful control, not continuing risk.
            if context["permit_suspended"] and status == "SUSPENDED":
                risk = min(risk, 5.0)

            overall = max(overall, risk)
            reasons.extend(f"{permit.id}: {item}" for item in conflicts)

            evidence[permit.id] = {
                "type": permit_type,
                "status": status,
                "valid": self.read(permit, "valid", True),
                "risk_score": round(risk, 1),
                "conflicts": conflicts,
            }

        return AgentDecision(
            self.agent_id,
            self.agent_name,
            round(overall, 1),
            0.96,
            self.severity(overall),
            reasons or ["No active permit conflict detected"],
            evidence,
            [
                "Suspend conflicting permit"
                if overall >= 65
                else "Continue permit validation"
            ],
            self.now(),
        )
