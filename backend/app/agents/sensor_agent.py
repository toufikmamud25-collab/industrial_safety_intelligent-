from __future__ import annotations

from app.agents.base import AgentDecision, BaseAgent
from app.simulation.models import SimulationState


class SensorIntelligenceAgent(BaseAgent):
    agent_id = "sensor"
    agent_name = "Sensor Intelligence Agent"

    def evaluate(self, state: SimulationState) -> AgentDecision:
        context = self.emergency_context(state)
        scores: list[float] = []
        reasons: list[str] = []
        evidence: dict[str, dict] = {}

        for sensor in state.sensors.values():
            value = self.number(self.read(sensor, "value", 0.0))
            anomaly = self.number(self.read(sensor, "anomaly_score", 0.0))
            roc = self.number(self.read(sensor, "rate_of_change", 0.0))
            safe_min = self.read(sensor, "safe_min", None)
            safe_max = self.read(sensor, "safe_max", None)
            critical_min = self.read(sensor, "critical_min", None)
            critical_max = self.read(sensor, "critical_max", None)

            score = max(0.0, min(100.0, anomaly * 100.0))
            unsafe_high = safe_max is not None and value > self.number(safe_max)
            unsafe_low = safe_min is not None and value < self.number(safe_min)
            critical_high = (
                critical_max is not None and value > self.number(critical_max)
            )
            critical_low = (
                critical_min is not None and value < self.number(critical_min)
            )

            if critical_high or critical_low:
                score = max(score, 90.0)
            elif unsafe_high or unsafe_low:
                score = max(score, 60.0)

            # Positive ROC is dangerous for high-side hazards.
            # Negative ROC during mitigation means the hazard is improving,
            # so it must not be treated as a new CRITICAL event.
            moving_toward_safety = False
            if context["mitigation_started"]:
                if unsafe_high and roc < 0:
                    moving_toward_safety = True
                elif unsafe_low and roc > 0:
                    moving_toward_safety = True

            if abs(roc) > 0.15 and not moving_toward_safety:
                score = max(score, 65.0)

            if moving_toward_safety:
                score *= 0.72

            # Once inside the safe band, stale anomaly history should not
            # hold the plant in emergency forever.
            if not unsafe_high and not unsafe_low:
                if context["mitigation_started"]:
                    score = min(score, 20.0)
                else:
                    score = min(score, 35.0)

            score = max(0.0, min(100.0, score))
            scores.append(score)

            if score >= 45:
                reasons.append(
                    f"{sensor.id}: value={value:.2f}{self.read(sensor, 'unit', '')}, "
                    f"roc={roc:.3f}, anomaly={anomaly:.2f}"
                )

            evidence[sensor.id] = {
                "value": value,
                "unit": self.read(sensor, "unit", ""),
                "safe_min": safe_min,
                "safe_max": safe_max,
                "critical_min": critical_min,
                "critical_max": critical_max,
                "rate_of_change": roc,
                "anomaly_score": anomaly,
                "moving_toward_safety": moving_toward_safety,
                "score": round(score, 1),
                "status": self.read(sensor, "status", "unknown"),
            }

        score = max(scores or [0.0])
        confidence_values = [
            self.number(self.read(s, "confidence", 0.8), 0.8)
            for s in state.sensors.values()
        ]
        confidence = sum(confidence_values) / max(1, len(confidence_values))

        return AgentDecision(
            self.agent_id,
            self.agent_name,
            round(score, 1),
            round(confidence, 2),
            self.severity(score),
            reasons or ["Sensor values are within expected operating patterns"],
            evidence,
            ["Verify abnormal sensors" if score >= 45 else "Continue monitoring"],
            self.now(),
        )
