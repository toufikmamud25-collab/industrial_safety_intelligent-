from __future__ import annotations

from typing import Any

from app.agents.compliance_agent import ComplianceAgent
from app.agents.emergency_orchestrator import EmergencyResponseOrchestrator
from app.agents.equipment_agent import EquipmentHealthAgent
from app.agents.incident_pattern_agent import IncidentPatternAgent
from app.agents.permit_agent import PermitIntelligenceAgent
from app.agents.risk_fusion_agent import RiskFusionAgent
from app.agents.sensor_agent import SensorIntelligenceAgent
from app.agents.shift_agent import ShiftIntelligenceAgent
from app.agents.vision_agent import VisionIntelligenceAgent
from app.agents.worker_agent import WorkerSafetyAgent
from app.risk_engine.evaluator import RiskEvaluator


class AgentCoordinator:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.individual = [
            SensorIntelligenceAgent(),
            EquipmentHealthAgent(),
            PermitIntelligenceAgent(),
            VisionIntelligenceAgent(),
            WorkerSafetyAgent(),
            ShiftIntelligenceAgent(),
            ComplianceAgent(),
            IncidentPatternAgent(),
        ]
        self.risk_fusion = RiskFusionAgent(RiskEvaluator())
        self.emergency = EmergencyResponseOrchestrator()

    def evaluate(self, state: Any) -> dict[str, Any]:
        decisions = []
        enabled_agents = getattr(state, "enabled_agents", {})

        for agent in self.individual:
            if not enabled_agents.get(agent.agent_id, True):
                continue
            try:
                decisions.append(agent.evaluate(state))
            except Exception as exc:
                decisions.append(self._agent_error_decision(agent, exc))

        valid_decisions = [
            decision for decision in decisions
            if not isinstance(decision, dict)
            or not decision.get("agent_error", False)
        ]

        fusion = self.risk_fusion.evaluate_with_inputs(
            state,
            valid_decisions,
        )

        return {
            "agent_decisions": [
                self._serialize_decision(decision)
                for decision in decisions
            ],
            "fusion": fusion,
        }

    def create_emergency_plan(
        self,
        state: Any,
        assessment: dict[str, Any],
    ) -> dict[str, Any] | None:
        result = self.emergency.evaluate(state, assessment)
        if not result.get("activate", False):
            return None
        return result.get("plan")

    @staticmethod
    def _serialize_decision(decision: Any) -> dict[str, Any]:
        if isinstance(decision, dict):
            return decision
        if hasattr(decision, "to_dict"):
            return decision.to_dict()
        if hasattr(decision, "__dict__"):
            return dict(decision.__dict__)
        return {"value": str(decision)}

    @staticmethod
    def _agent_error_decision(agent: Any, exc: Exception) -> dict[str, Any]:
        return {
            "agent_id": getattr(agent, "agent_id", agent.__class__.__name__),
            "agent_error": True,
            "severity": "CAUTION",
            "score": 0,
            "reasons": [
                f"Agent evaluation failed: {type(exc).__name__}: {exc}"
            ],
            "recommendations": [
                "Inspect agent logs and retain remaining safety-agent outputs."
            ],
        }


coordinator = AgentCoordinator()
