from __future__ import annotations

from dataclasses import asdict

from app.agents.base import AgentDecision, BaseAgent
from app.risk_engine.evaluator import RiskEvaluator
from app.simulation.models import SimulationState


class RiskFusionAgent(BaseAgent):
    agent_id = "risk_fusion"
    agent_name = "Risk Fusion Agent"

    def __init__(self, evaluator: RiskEvaluator):
        self.evaluator = evaluator

    def evaluate_with_inputs(
        self,
        state: SimulationState,
        decisions: list[AgentDecision],
    ) -> dict:
        serialized = [
            decision if isinstance(decision, dict) else asdict(decision)
            for decision in decisions
        ]
        result = self.evaluator.evaluate(state, serialized)

        # Include all contributing scores for frontend/debug visibility.
        result["agent_scores"] = {
            item.get("agent_id", "unknown"): item.get("score", 0)
            for item in serialized
        }
        return result

    def evaluate(self, state: SimulationState) -> AgentDecision:
        result = self.evaluator.evaluate(state, [])
        score = result["final_score"]
        return AgentDecision(
            self.agent_id,
            self.agent_name,
            score,
            result["confidence"],
            result["severity"],
            result["reasons"],
            result,
            result["recommended_actions"],
            self.now(),
        )
