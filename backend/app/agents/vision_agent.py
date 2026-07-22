from __future__ import annotations

from app.agents.base import AgentDecision, BaseAgent
from app.simulation.models import SimulationState


class VisionIntelligenceAgent(BaseAgent):
    agent_id = "vision"
    agent_name = "Vision Intelligence Agent"

    def evaluate(self, state: SimulationState) -> AgentDecision:
        context = self.emergency_context(state)
        score = 0.0
        reasons: list[str] = []
        evidence: dict[str, dict] = {}
        confidence_values: list[float] = []

        for camera in state.vision.values():
            smoke = self.number(self.read(camera, "smoke_confidence", 0.0))
            fire = self.number(self.read(camera, "fire_confidence", 0.0))
            restricted = bool(self.read(camera, "restricted_entry", False))
            ppe_violations = int(self.number(self.read(camera, "ppe_violations", 0)))

            local = max(smoke, fire) * 100.0
            if restricted:
                local = max(local, 70.0)
            if ppe_violations:
                local = max(local, min(80.0, ppe_violations * 20.0))

            # Once suppression/ventilation has reduced visual hazard
            # below actionable levels, the score must return to normal.
            if context["mitigation_started"] and smoke < 0.10 and fire < 0.10:
                local = min(local, 10.0)

            score = max(score, local)
            confidence_values.append(max(0.65, smoke, fire))

            evidence[camera.camera_id] = {
                "smoke": smoke,
                "fire": fire,
                "workers": self.read(camera, "worker_count", 0),
                "ppe_violations": ppe_violations,
                "restricted_entry": restricted,
                "status": self.read(camera, "camera_status", "unknown"),
                "score": round(local, 1),
            }

            if local >= 45:
                reasons.append(
                    f"{camera.camera_id}: smoke={smoke:.2f}, "
                    f"fire={fire:.2f}, PPE violations={ppe_violations}"
                )

        confidence = sum(confidence_values) / max(1, len(confidence_values))
        return AgentDecision(
            self.agent_id,
            self.agent_name,
            round(score, 1),
            round(confidence, 2),
            self.severity(score),
            reasons or ["No actionable visual hazard detected"],
            evidence,
            ["Review CCTV evidence" if score >= 45 else "Continue camera monitoring"],
            self.now(),
        )
