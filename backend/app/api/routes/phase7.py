from __future__ import annotations

from datetime import datetime, timedelta, timezone
from io import BytesIO
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models import (
    AgentDecision,
    Alert,
    AuditLog,
    Equipment,
    Incident,
    IncidentTimeline,
    Notification,
    Permit,
    RiskAssessment,
    Worker,
)
from app.schemas.common import ApiResponse
from app.services.runtime_state import runtime_state


router = APIRouter(
    prefix="/api",
    tags=["Phase 7 Operations"],
)


DEMO_ACTOR = "demo-operator"


def row_dict(row) -> dict:
    return {
        column.name: getattr(row, column.name)
        for column in row.__table__.columns
    }


@router.get("/analytics/overview")
async def analytics_overview(
    hours: int = Query(24, ge=1, le=720),
    db: AsyncSession = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    since_naive = since.replace(tzinfo=None)

    incidents = (
        await db.scalars(
            select(Incident).where(
                Incident.detected_at >= since_naive
            )
        )
    ).all()

    risks = (
        await db.scalars(
            select(RiskAssessment)
            .where(
                RiskAssessment.timestamp >= since_naive
            )
            .order_by(RiskAssessment.timestamp)
        )
    ).all()

    alerts = (
        await db.scalars(
            select(Alert)
        )
    ).all()

    equipment = (
        await db.scalars(
            select(Equipment)
        )
    ).all()

    workers = (
        await db.scalars(
            select(Worker)
        )
    ).all()

    permits = (
        await db.scalars(
            select(Permit)
        )
    ).all()

    agents = (
        await db.scalars(
            select(AgentDecision)
            .order_by(
                AgentDecision.timestamp.desc()
            )
            .limit(100)
        )
    ).all()

    trend = [
        {
            "timestamp": risk.timestamp,
            "score": risk.risk_score,
            "severity": risk.severity,
            "zone_id": risk.zone_id,
        }
        for risk in risks[-60:]
    ]

    agent_confidences = [
        float(agent.confidence or 0)
        for agent in agents
    ]

    return ApiResponse(
        data={
            "window_hours": hours,
            "kpis": {
                "incidents": len(incidents),
                "open_incidents": sum(
                    incident.status != "CLOSED"
                    for incident in incidents
                ),
                "critical_alerts": sum(
                    alert.status == "active"
                    and alert.severity
                    in {
                        "CRITICAL",
                        "EMERGENCY",
                    }
                    for alert in alerts
                ),
                "equipment_at_risk": sum(
                    float(item.health_score or 0) < 65
                    for item in equipment
                ),
                "workers_exposed": sum(
                    worker.evacuation_status
                    in {
                        "evacuating",
                        "missing",
                    }
                    for worker in workers
                ),
                "unsafe_permits": sum(
                    permit.status != "active"
                    for permit in permits
                ),
                "average_agent_confidence": (
                    round(
                        sum(agent_confidences)
                        / len(agent_confidences),
                        3,
                    )
                    if agent_confidences
                    else 0
                ),
            },
            "incidents_by_severity": {
                severity: sum(
                    incident.severity == severity
                    for incident in incidents
                )
                for severity in [
                    "NORMAL",
                    "CAUTION",
                    "HIGH",
                    "CRITICAL",
                    "EMERGENCY",
                ]
            },
            "risk_trend": trend,
            "equipment_health_bands": {
                "healthy": sum(
                    float(item.health_score or 0) >= 80
                    for item in equipment
                ),
                "watch": sum(
                    60
                    <= float(item.health_score or 0)
                    < 80
                    for item in equipment
                ),
                "critical": sum(
                    float(item.health_score or 0) < 60
                    for item in equipment
                ),
            },
            "generated_at": datetime.now(
                timezone.utc
            ),
        }
    )


@router.get("/audit-logs")
async def audit_logs(
    limit: int = Query(
        100,
        ge=1,
        le=500,
    ),
    action: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    statement = (
        select(AuditLog)
        .order_by(
            AuditLog.timestamp.desc()
        )
        .limit(limit)
    )

    if action:
        statement = statement.where(
            AuditLog.action == action
        )

    rows = (
        await db.scalars(statement)
    ).all()

    return ApiResponse(
        data=[
            row_dict(row)
            for row in rows
        ]
    )


@router.get("/notifications")
async def notifications(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    statement = (
        select(Notification)
        .order_by(
            Notification.created_at.desc()
        )
        .limit(200)
    )

    if status:
        statement = statement.where(
            Notification.status == status
        )

    rows = (
        await db.scalars(statement)
    ).all()

    return ApiResponse(
        data=[
            row_dict(row)
            for row in rows
        ]
    )


@router.post("/notifications/test")
async def create_notification(
    channel: str = "in_app",
    recipient: str = "control-room",
    db: AsyncSession = Depends(get_db),
):
    item = Notification(
        id=f"NOTIF-{uuid4().hex[:10].upper()}",
        recipient=recipient,
        channel=channel,
        subject="Industrial safety test notification",
        body=(
            "Phase 7 notification delivery validation."
        ),
        status=(
            "delivered"
            if settings.notification_delivery_mode
            == "simulation"
            else "pending"
        ),
    )

    db.add(item)

    db.add(
        AuditLog(
            timestamp=datetime.now(
                timezone.utc
            ),
            actor=DEMO_ACTOR,
            action="create_notification",
            resource_type="notification",
            resource_id=item.id,
            details={
                "channel": channel,
                "recipient": recipient,
            },
        )
    )

    await db.commit()
    await db.refresh(item)

    runtime_state.metrics[
        "notifications_processed"
    ] += 1

    return ApiResponse(
        data=row_dict(item)
    )


@router.get("/observability/metrics")
async def metrics():
    return ApiResponse(
        data=runtime_state.snapshot()
    )


@router.get(
    "/observability/health/dependencies"
)
async def dependency_health(
    db: AsyncSession = Depends(get_db),
):
    try:
        await db.scalar(
            select(func.count()).select_from(
                Incident
            )
        )
        database_status = "healthy"
    except Exception:
        database_status = "unhealthy"

    return ApiResponse(
        data={
            "database": database_status,
            "redis": (
                "healthy"
                if runtime_state.redis
                else "fallback-memory"
            ),
            "background_worker": (
                "healthy"
                if runtime_state.snapshot().get(
                    "active_background_tasks",
                    0,
                )
                > 0
                else "inactive"
            ),
            "timestamp": datetime.now(
                timezone.utc
            ),
        }
    )


@router.get(
    "/reports/incident/{incident_id}/pdf"
)
async def incident_pdf(
    incident_id: str,
    db: AsyncSession = Depends(get_db),
):
    incident = await db.get(
        Incident,
        incident_id,
    )

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    timeline = (
        await db.scalars(
            select(IncidentTimeline)
            .where(
                IncidentTimeline.incident_id
                == incident_id
            )
            .order_by(
                IncidentTimeline.timestamp
            )
        )
    ).all()

    buffer = BytesIO()
    styles = getSampleStyleSheet()
    story = []

    story.extend(
        [
            Paragraph(
                settings.report_company_name,
                styles["Title"],
            ),
            Paragraph(
                (
                    "Preliminary Industrial Safety "
                    "Incident Report"
                ),
                styles["Heading1"],
            ),
            Spacer(1, 12),
        ]
    )

    details = [
        [
            "Incident ID",
            str(incident.id),
        ],
        [
            "Type",
            str(incident.incident_type),
        ],
        [
            "Zone",
            str(incident.zone_id),
        ],
        [
            "Severity",
            str(incident.severity),
        ],
        [
            "Status",
            str(incident.status),
        ],
        [
            "Risk score",
            str(incident.risk_score),
        ],
        [
            "Confidence",
            str(incident.confidence),
        ],
        [
            "Detected",
            str(incident.detected_at),
        ],
    ]

    table = Table(
        details,
        colWidths=[
            120,
            350,
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.4,
                    colors.grey,
                ),
                (
                    "BACKGROUND",
                    (0, 0),
                    (0, -1),
                    colors.lightgrey,
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "TOP",
                ),
            ]
        )
    )

    story.extend(
        [
            table,
            Spacer(1, 16),
            Paragraph(
                "Incident timeline",
                styles["Heading2"],
            ),
        ]
    )

    for event in timeline:
        story.extend(
            [
                Paragraph(
                    (
                        f"<b>{event.timestamp}</b> — "
                        f"{event.event_type}: "
                        f"{event.message}"
                    ),
                    styles["BodyText"],
                ),
                Spacer(1, 5),
            ]
        )

    story.extend(
        [
            Spacer(1, 12),
            Paragraph(
                (
                    "Simulation disclaimer: This "
                    "prototype report supports "
                    "demonstration and decision "
                    "assistance. It is not a certified "
                    "regulatory record or direct "
                    "industrial control instruction."
                ),
                styles["Italic"],
            ),
        ]
    )

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    document.build(story)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{incident_id}.pdf"'
            )
        },
    )