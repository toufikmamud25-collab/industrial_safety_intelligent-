from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from app.simulation.models import SimulationState


@dataclass
class AgentDecision:
    agent_id: str
    agent_name: str
    score: float
    confidence: float
    severity: str
    reasons: list[str]
    evidence: dict[str, Any]
    recommendations: list[str]
    timestamp: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class BaseAgent(ABC):
    agent_id = "base"
    agent_name = "Base Agent"

    @abstractmethod
    def evaluate(self, state: SimulationState) -> AgentDecision:
        raise NotImplementedError

    @staticmethod
    def now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def severity(score: float) -> str:
        if score >= 85:
            return "EMERGENCY"
        if score >= 65:
            return "CRITICAL"
        if score >= 45:
            return "HIGH"
        if score >= 25:
            return "CAUTION"
        return "NORMAL"

    @staticmethod
    def read(obj: Any, key: str, default: Any = None) -> Any:
        if obj is None:
            return default
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)

    @staticmethod
    def number(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def emergency_context(state: SimulationState) -> dict[str, Any]:
        emergency = getattr(state, "emergency", {}) or {}
        return {
            "active": bool(getattr(state, "active_incident_id", None)),
            "response_state": str(emergency.get("response_state", "")).upper(),
            "mitigation_started": bool(emergency.get("mitigation_started", False)),
            "evacuation_started": bool(emergency.get("evacuation_started", False)),
            "equipment_isolated": bool(emergency.get("equipment_isolated", False)),
            "permit_suspended": bool(emergency.get("permit_suspended", False)),
            "ventilation_active": bool(emergency.get("ventilation_active", False)),
            "fire_suppression_active": bool(
                emergency.get("fire_suppression_active", False)
            ),
            "worker_accounting_confirmed": bool(
                emergency.get("worker_accounting_confirmed", False)
            ),
        }
