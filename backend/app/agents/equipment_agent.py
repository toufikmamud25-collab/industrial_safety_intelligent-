from __future__ import annotations

from app.agents.base import AgentDecision, BaseAgent
from app.simulation.models import SimulationState


class EquipmentHealthAgent(BaseAgent):
    agent_id = "equipment"
    agent_name = "Equipment Health Agent"

    def evaluate(self, state: SimulationState) -> AgentDecision:
        context = self.emergency_context(state)
        scores: list[float] = []
        reasons: list[str] = []
        evidence: dict[str, dict] = {}

        for equipment in state.equipment.values():
            health = self.number(self.read(equipment, "health", 100.0), 100.0)
            failure_probability = self.number(
                self.read(equipment, "failure_probability", 0.0)
            )
            vibration = self.number(self.read(equipment, "vibration", 0.0))
            overdue = bool(self.read(equipment, "maintenance_overdue", False))
            isolated = bool(self.read(equipment, "isolated", False))
            operating_state = str(
                self.read(equipment, "operating_state", "")
            ).upper()

            risk = max(100.0 - health, failure_probability * 100.0)

            if overdue:
                risk += 15.0
            if vibration > 7.0:
                risk += 15.0

            safe_shutdown = isolated and operating_state in {
                "ISOLATED",
                "SAFE_SHUTDOWN",
                "SHUTDOWN",
            }

            # Intentional isolation is a successful safety control.
            # It should reduce operational risk once the dangerous
            # physical readings have normalized.
            if context["mitigation_started"] and safe_shutdown:
                if vibration <= 7.0 and failure_probability < 0.40:
                    risk *= 0.30
                else:
                    risk *= 0.65

            risk = max(0.0, min(100.0, risk))
            scores.append(risk)

            if risk >= 45:
                reasons.append(
                    f"{equipment.id}: health={health:.0f}%, "
                    f"failure probability={failure_probability:.2f}, "
                    f"state={operating_state}"
                )

            evidence[equipment.id] = {
                "health": health,
                "failure_probability": failure_probability,
                "remaining_useful_life_hours": self.read(
                    equipment, "remaining_useful_life_hours", None
                ),
                "maintenance_overdue": overdue,
                "vibration": vibration,
                "isolated": isolated,
                "operating_state": operating_state,
                "safe_shutdown": safe_shutdown,
                "score": round(risk, 1),
            }

        score = max(scores or [0.0])
        return AgentDecision(
            self.agent_id,
            self.agent_name,
            round(score, 1),
            0.91,
            self.severity(score),
            reasons or ["No equipment requires urgent intervention"],
            evidence,
            [
                "Inspect degraded equipment"
                if score >= 45
                else "Maintain isolated assets in safe shutdown until review"
                if context["equipment_isolated"]
                else "Follow preventive-maintenance schedule"
            ],
            self.now(),
        )
