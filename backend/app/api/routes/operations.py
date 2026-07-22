from __future__ import annotations

import csv
from datetime import datetime, timezone
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models import (
    Alert,
    AuditLog,
    ComplianceFinding,
    EmergencyAction,
    Equipment,
    Incident,
    IncidentTimeline,
    MaintenanceRecord,
    Permit,
    VisionDetection,
    Worker,
    WorkerLocation,
)
from app.schemas.common import ApiResponse


router = APIRouter(
    prefix="/api",
    tags=["Operations"],
)


DEMO_USERNAME = "demo-operator"
DEMO_FULL_NAME = "Demo Control Room Operator"


def row_dict(row) -> dict:
    return {
        column.name: getattr(row, column.name)
        for column in row.__table__.columns
    }


async def audit(
    db: AsyncSession,
    action: str,
    resource_type: str,
    resource_id: str | None,
    details: dict,
) -> None:
    db.add(
        AuditLog(
            timestamp=datetime.now(timezone.utc),
            actor=DEMO_USERNAME,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
        )
    )


@router.get("/incidents")
async def list_incidents(
    severity: str | None = None,
    status: str | None = None,
    zone_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    statement = select(Incident).order_by(
        Incident.detected_at.desc()
    )

    if severity:
        statement = statement.where(
            Incident.severity == severity
        )

    if status:
        statement = statement.where(
            Incident.status == status
        )

    if zone_id:
        statement = statement.where(
            Incident.zone_id == zone_id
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


@router.get("/incidents/{incident_id}")
async def incident_detail(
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

    actions = (
        await db.scalars(
            select(EmergencyAction)
            .where(
                EmergencyAction.incident_id
                == incident_id
            )
            .order_by(
                EmergencyAction.created_at
            )
        )
    ).all()

    return ApiResponse(
        data={
            "incident": row_dict(incident),
            "timeline": [
                row_dict(item)
                for item in timeline
            ],
            "actions": [
                row_dict(item)
                for item in actions
            ],
        }
    )


@router.post(
    "/incidents/{incident_id}/acknowledge"
)
async def acknowledge_incident(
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

    if incident.status not in {
        "CLOSED",
        "FALSE_POSITIVE",
    }:
        incident.status = "ACKNOWLEDGED"

    db.add(
        IncidentTimeline(
            incident_id=incident_id,
            timestamp=datetime.now(
                timezone.utc
            ),
            event_type="ACKNOWLEDGED",
            message=(
                "Incident acknowledged by "
                f"{DEMO_FULL_NAME}"
            ),
            details={
                "actor": DEMO_USERNAME,
            },
        )
    )

    await audit(
        db=db,
        action="acknowledge",
        resource_type="incident",
        resource_id=incident_id,
        details={},
    )

    await db.commit()
    await db.refresh(incident)

    return ApiResponse(
        data=row_dict(incident)
    )


@router.post("/incidents/{incident_id}/close")
async def close_incident(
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

    incident.status = "CLOSED"
    incident.closed_at = datetime.now(
        timezone.utc
    )

    db.add(
        IncidentTimeline(
            incident_id=incident_id,
            timestamp=incident.closed_at,
            event_type="CLOSED",
            message=(
                "Incident closed by "
                f"{DEMO_FULL_NAME}"
            ),
            details={
                "actor": DEMO_USERNAME,
            },
        )
    )

    await audit(
        db=db,
        action="close",
        resource_type="incident",
        resource_id=incident_id,
        details={},
    )

    await db.commit()
    await db.refresh(incident)

    return ApiResponse(
        data=row_dict(incident)
    )


@router.get("/maintenance")
async def maintenance(
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.scalars(
            select(MaintenanceRecord)
            .order_by(
                MaintenanceRecord.scheduled_at.desc()
            )
        )
    ).all()

    return ApiResponse(
        data=[
            row_dict(row)
            for row in rows
        ]
    )


@router.post(
    "/maintenance/{record_id}/complete"
)
async def complete_maintenance(
    record_id: int,
    db: AsyncSession = Depends(get_db),
):
    record = await db.get(
        MaintenanceRecord,
        record_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Maintenance record not found",
        )

    record.status = "completed"
    record.completed_at = datetime.now(
        timezone.utc
    )

    equipment = await db.get(
        Equipment,
        record.equipment_id,
    )

    if equipment is not None:
        health_score = float(
            equipment.health_score or 0
        )

        failure_probability = float(
            equipment.failure_probability or 0
        )

        equipment.health_score = min(
            100,
            health_score + 12,
        )

        equipment.failure_probability = max(
            0.01,
            failure_probability - 0.08,
        )

    await audit(
        db=db,
        action="complete",
        resource_type="maintenance",
        resource_id=str(record_id),
        details={
            "equipment_id": record.equipment_id,
        },
    )

    await db.commit()
    await db.refresh(record)

    return ApiResponse(
        data=row_dict(record)
    )


@router.get("/permits")
async def all_permits(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    statement = select(Permit).order_by(
        Permit.valid_until
    )

    if status:
        statement = statement.where(
            Permit.status == status
        )

    rows = (
        await db.scalars(statement)
    ).all()

    now = datetime.now(timezone.utc)
    data = []

    for row in rows:
        item = row_dict(row)

        valid_until = row.valid_until

        if valid_until is None:
            item["expired"] = True
            item["minutes_remaining"] = 0
        else:
            if valid_until.tzinfo is None:
                valid_until = valid_until.replace(
                    tzinfo=timezone.utc
                )

            item["expired"] = valid_until < now
            item["minutes_remaining"] = round(
                (
                    valid_until - now
                ).total_seconds()
                / 60
            )

        data.append(item)

    return ApiResponse(data=data)


@router.post("/permits/{permit_id}/suspend")
async def suspend_permit(
    permit_id: str,
    db: AsyncSession = Depends(get_db),
):
    permit = await db.get(
        Permit,
        permit_id,
    )

    if permit is None:
        raise HTTPException(
            status_code=404,
            detail="Permit not found",
        )

    permit.status = "suspended"

    await audit(
        db=db,
        action="suspend",
        resource_type="permit",
        resource_id=permit_id,
        details={},
    )

    await db.commit()
    await db.refresh(permit)

    return ApiResponse(
        data=row_dict(permit)
    )


@router.post("/permits/{permit_id}/validate")
async def validate_permit(
    permit_id: str,
    db: AsyncSession = Depends(get_db),
):
    permit = await db.get(
        Permit,
        permit_id,
    )

    if permit is None:
        raise HTTPException(
            status_code=404,
            detail="Permit not found",
        )

    now = datetime.now(timezone.utc)

    valid_from = permit.valid_from
    valid_until = permit.valid_until

    if (
        valid_from is None
        or valid_until is None
    ):
        valid = False
    else:
        if valid_from.tzinfo is None:
            valid_from = valid_from.replace(
                tzinfo=timezone.utc
            )

        if valid_until.tzinfo is None:
            valid_until = valid_until.replace(
                tzinfo=timezone.utc
            )

        valid = (
            permit.status == "active"
            and valid_from <= now <= valid_until
        )

    conflicts = []

    if (
        permit.permit_type == "hot_work"
        and permit.zone_id
        in {
            "COKE-01",
            "GAS-STORE-01",
        }
    ):
        conflicts.append(
            "Hot work requires continuous "
            "gas monitoring"
        )

    recommended_action = (
        "continue_with_controls"
        if valid and not conflicts
        else "review_or_suspend"
    )

    return ApiResponse(
        data={
            "permit_id": permit_id,
            "valid": valid,
            "conflicts": conflicts,
            "recommended_action": (
                recommended_action
            ),
        }
    )


@router.get("/workers/exposure")
async def worker_exposure(
    db: AsyncSession = Depends(get_db),
):
    workers = (
        await db.scalars(
            select(Worker).order_by(
                Worker.id
            )
        )
    ).all()

    locations = (
        await db.scalars(
            select(WorkerLocation)
            .order_by(
                WorkerLocation.timestamp.desc()
            )
        )
    ).all()

    latest_locations = {}

    for location in locations:
        latest_locations.setdefault(
            location.worker_id,
            location,
        )

    data = []

    for worker in workers:
        location = latest_locations.get(
            worker.id
        )

        item = row_dict(worker)

        ppe_status = (
            worker.ppe_status
            if isinstance(
                worker.ppe_status,
                dict,
            )
            else {}
        )

        item.update(
            {
                "zone_id": (
                    location.zone_id
                    if location
                    else "UNKNOWN"
                ),
                "last_seen": (
                    location.timestamp
                    if location
                    else None
                ),
                "exposed": (
                    worker.evacuation_status
                    in {
                        "evacuating",
                        "missing",
                    }
                ),
                "ppe_compliant": (
                    all(ppe_status.values())
                    if ppe_status
                    else False
                ),
            }
        )

        data.append(item)

    return ApiResponse(data=data)


@router.get("/vision/detections")
async def detections(
    zone_id: str | None = None,
    detection_type: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    statement = (
        select(VisionDetection)
        .order_by(
            VisionDetection.timestamp.desc()
        )
        .limit(200)
    )

    if zone_id:
        statement = statement.where(
            VisionDetection.zone_id == zone_id
        )

    if detection_type:
        statement = statement.where(
            VisionDetection.detection_type
            == detection_type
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


@router.get("/compliance/findings")
async def findings(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    statement = select(
        ComplianceFinding
    ).order_by(
        ComplianceFinding.created_at.desc()
    )

    if status:
        statement = statement.where(
            ComplianceFinding.status == status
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


@router.post(
    "/compliance/findings/{finding_id}/resolve"
)
async def resolve_finding(
    finding_id: str,
    db: AsyncSession = Depends(get_db),
):
    finding = await db.get(
        ComplianceFinding,
        finding_id,
    )

    if finding is None:
        raise HTTPException(
            status_code=404,
            detail="Finding not found",
        )

    finding.status = "resolved"

    await audit(
        db=db,
        action="resolve",
        resource_type="compliance_finding",
        resource_id=finding_id,
        details={},
    )

    await db.commit()
    await db.refresh(finding)

    return ApiResponse(
        data=row_dict(finding)
    )


@router.get("/reports/incident/{incident_id}")
async def incident_report(
    incident_id: str,
    format: str = Query(
        "json",
        pattern="^(json|csv)$",
    ),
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

    payload = {
        "report_type": (
            "preliminary_incident_report"
        ),
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "incident": row_dict(incident),
        "timeline": [
            row_dict(item)
            for item in timeline
        ],
        "disclaimer": (
            "Hackathon simulation report; "
            "requires safety officer review."
        ),
    }

    if format == "json":
        return JSONResponse(
            jsonable_encoder(payload)
        )

    output = StringIO()
    writer = csv.writer(output)

    writer.writerow(
        [
            "timestamp",
            "event_type",
            "message",
        ]
    )

    for item in timeline:
        timestamp = (
            item.timestamp.isoformat()
            if item.timestamp
            else ""
        )

        writer.writerow(
            [
                timestamp,
                item.event_type,
                item.message,
            ]
        )

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                "attachment; "
                f"filename={incident_id}.csv"
            )
        },
    )


@router.get("/reports/daily-risk")
async def daily_risk_report(
    db: AsyncSession = Depends(get_db),
):
    incidents = (
        await db.scalars(
            select(Incident)
            .order_by(
                Incident.detected_at.desc()
            )
            .limit(50)
        )
    ).all()

    alerts = (
        await db.scalars(
            select(Alert)
            .order_by(
                Alert.created_at.desc()
            )
            .limit(100)
        )
    ).all()

    return ApiResponse(
        data={
            "generated_at": datetime.now(
                timezone.utc
            ),
            "incident_count": len(incidents),
            "open_incidents": sum(
                incident.status != "CLOSED"
                for incident in incidents
            ),
            "critical_alerts": sum(
                alert.severity
                in {
                    "CRITICAL",
                    "EMERGENCY",
                }
                and alert.status == "active"
                for alert in alerts
            ),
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
            "review_required": True,
        }
    )