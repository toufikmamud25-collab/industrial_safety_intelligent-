from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


EventType = Literal[
    "initial_state",
    "heartbeat",
    "sensor_update",
    "equipment_update",
    "worker_location_update",
    "permit_update",
    "vision_detection",
    "zone_risk_update",
    "compound_risk_detected",
    "alert_created",
    "alert_escalated",
    "emergency_triggered",
    "emergency_response_update",
    "evacuation_update",
    "agent_decision",
    "incident_timeline_update",
    "simulation_error",
    "error",
]


class EventEnvelope(BaseModel):
    event_id: str = Field(
        default_factory=lambda: (
            f"EVT-{uuid4().hex[:12].upper()}"
        )
    )

    event_type: EventType

    timestamp: datetime = Field(
        default_factory=lambda: (
            datetime.now(timezone.utc)
        )
    )

    plant_id: str
    zone_id: str | None = None
    source_id: str | None = None
    correlation_id: str | None = None
    severity: str = "NORMAL"

    payload: dict[str, Any] = Field(
        default_factory=dict
    )

    metadata: dict[str, Any] = Field(
        default_factory=lambda: {
            "simulation": True,
            "schema_version": "1.1",
        }
    )