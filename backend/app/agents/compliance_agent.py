from __future__ import annotations

from app.agents.base import AgentDecision, BaseAgent
from app.simulation.models import SimulationState


class ComplianceAgent(BaseAgent):
    agent_id = "compliance"
    agent_name = "Compliance Agent"

    def evaluate(self, state: SimulationState) -> AgentDecision:
        context = self.emergency_context(state)
        findings: list[str] = []

        if any(
            bool(self.read(item, "maintenance_overdue", False))
            for item in state.equipment.values()
        ):
            findings.append("Overdue maintenance exists")

        if any(
            str(self.read(permit, "status", "")).upper() == "ACTIVE"
            and not bool(self.read(permit, "valid", True))
            for permit in state.permits.values()
        ):
            findings.append("Invalid permit remains active")

        if any(
            str(self.read(camera, "camera_status", "")).lower() != "online"
            for camera in state.vision.values()
        ):
            findings.append("Safety camera unavailable")

        coke_zone = state.zones.get("COKE-01")
        if coke_zone and bool(self.read(coke_zone, "exits_blocked", False)):
            findings.append("Emergency exit is blocked")

        score = min(100.0, len(findings) * 28.0)

        # Successfully suspended permits do not remain a live
        # compliance emergency after lockout.
        if context["permit_suspended"]:
            active_invalid = any(
                str(self.read(permit, "status", "")).upper() == "ACTIVE"
                and not bool(self.read(permit, "valid", True))
                for permit in state.permits.values()
            )
            if not active_invalid:
                findings = [
                    item for item in findings
                    if item != "Invalid permit remains active"
                ]
                score = min(100.0, len(findings) * 28.0)

        return AgentDecision(
            self.agent_id,
            self.agent_name,
            float(score),
            0.94,
            self.severity(score),
            findings or ["No material compliance deviation detected"],
            {"findings": findings},
            ["Open corrective actions" if findings else "Maintain compliance checks"],
            self.now(),
        )
