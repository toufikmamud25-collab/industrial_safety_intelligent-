from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import hash_password
from app.models import (Alert, ComplianceFinding, EmergencyAction, Equipment, Incident, IncidentTimeline, MaintenanceRecord, Permit, Plant, PlantZone, Sensor, Shift, User, VisionDetection, Worker, WorkerLocation)

ZONE_DEFS = [
    ("COKE-01", "Coke Oven Battery", "coke_oven", 0, 0),
    ("BF-01", "Blast Furnace", "blast_furnace", 18, 0),
    ("BOILER-01", "Boiler Unit", "boiler", 36, 0),
    ("GAS-STORE-01", "Gas Storage Area", "gas_storage", 0, 18),
    ("TANK-FARM-01", "Chemical Tank Farm", "tank_farm", 18, 18),
    ("COMP-01", "Compressor Station", "compressor", 36, 18),
    ("WORKSHOP-01", "Maintenance Workshop", "workshop", 0, 36),
    ("VESSEL-01", "Confined-Space Vessel", "confined_space", 18, 36),
    ("CONTROL-01", "Control Room", "control_room", 36, 36),
    ("ASSEMBLY-01", "Worker Assembly Area", "assembly", 54, 36),
]


async def seed_database(db: AsyncSession) -> None:
    existing = await db.scalar(select(func.count()).select_from(Plant))
    now = datetime.now(timezone.utc)

    if not existing:
        users = [
            User(username="admin", full_name="Plant Administrator", password_hash=hash_password("admin123"), role="plant_administrator"),
            User(username="operator", full_name="Control Room Operator", password_hash=hash_password("operator123"), role="control_room_operator"),
            User(username="safety", full_name="Safety Officer", password_hash=hash_password("safety123"), role="safety_officer"),
            User(username="maintenance", full_name="Maintenance Engineer", password_hash=hash_password("maintenance123"), role="maintenance_engineer"),
            User(username="commander", full_name="Emergency Commander", password_hash=hash_password("commander123"), role="emergency_commander"),
            User(username="auditor", full_name="Safety Auditor", password_hash=hash_password("auditor123"), role="auditor"),
            User(username="viewer", full_name="Read-only Viewer", password_hash=hash_password("viewer123"), role="viewer"),
        ]
        db.add_all(users)
        db.add(Plant(id="PLANT-001", name="Suraksha Integrated Steel Works", plant_type="integrated_steel_plant", location="India", status="operational"))
        for zone_id, name, zone_type, x, z in ZONE_DEFS:
            db.add(PlantZone(id=zone_id, plant_id="PLANT-001", name=name, zone_type=zone_type, geometry={"x": x, "y": 0, "z": z, "width": 14, "depth": 14}))

        equipment_types = ["fan", "furnace", "boiler", "compressor", "pump"]
        for i in range(25):
            zone_id = ZONE_DEFS[i % len(ZONE_DEFS)][0]
            equipment_type = equipment_types[i % len(equipment_types)]
            db.add(Equipment(
                id=f"EQ-{i+1:03d}", zone_id=zone_id, name=f"{equipment_type.replace('_', ' ').title()} {i+1:02d}",
                equipment_type=equipment_type, health_score=92 - (i % 7), failure_probability=round(0.02 + (i % 6) * 0.01, 3),
                maintenance_due_at=datetime.now(timezone.utc) + timedelta(days=10 - (i % 5)), metadata_json={"manufacturer": "Demo Industrial Systems"},
            ))

        sensor_types = [
            ("methane", "%LEL", 0.5, 1.0), ("temperature", "°C", 80, 120),
            ("pressure", "bar", 8, 10), ("vibration", "mm/s", 5, 8),
            ("oxygen", "%", 19.5, 18), ("carbon_monoxide", "ppm", 25, 50),
        ]
        for i in range(60):
            zone_id = ZONE_DEFS[i % len(ZONE_DEFS)][0]
            sensor_type, unit, warning, critical = sensor_types[i % len(sensor_types)]
            initial = {"methane": 0.08, "temperature": 42, "pressure": 4.2, "vibration": 2.1, "oxygen": 20.8, "carbon_monoxide": 4}[sensor_type]
            db.add(Sensor(
                id=f"SNS-{i+1:03d}", zone_id=zone_id, equipment_id=f"EQ-{(i % 25)+1:03d}", sensor_type=sensor_type,
                unit=unit, current_value=initial, warning_threshold=warning, critical_threshold=critical, status="online",
            ))

        roles = ["operator", "welder", "technician", "safety_attendant", "maintenance_fitter"]
        for i in range(30):
            db.add(Worker(
                id=f"WORKER-{i+1:03d}", name=f"Demo Worker {i+1:02d}", job_role=roles[i % len(roles)],
                authorization_level="confined_space" if i % 7 == 0 else "standard",
                ppe_status={"helmet": True, "jacket": True, "gloves": i % 9 != 0}, evacuation_status="not_required",
            ))

        permit_types = ["hot_work", "confined_space", "electrical_isolation", "maintenance"]
        for i in range(10):
            db.add(Permit(
                id=f"PTW-{101+i}", zone_id=ZONE_DEFS[i % len(ZONE_DEFS)][0], equipment_id=f"EQ-{(i % 25)+1:03d}",
                permit_type=permit_types[i % len(permit_types)], status="active" if i < 6 else "closed",
                valid_from=now - timedelta(hours=1), valid_until=now + timedelta(hours=7), issuer="Demo Safety Office",
                precautions=["Verify isolation", "Confirm atmospheric test", "Maintain communication"],
            ))

        for i, name in enumerate(["Morning", "Evening", "Night"]):
            db.add(Shift(id=f"SHIFT-{i+1}", plant_id="PLANT-001", name=name, starts_at=now + timedelta(hours=i*8), ends_at=now + timedelta(hours=(i+1)*8)))

    existing_incidents = await db.scalar(select(func.count()).select_from(Incident))
    if not existing_incidents:
        # Phase 6 operational history
        for i in range(20):
            scheduled = now - timedelta(days=12-i)
            db.add(MaintenanceRecord(equipment_id=f"EQ-{(i%25)+1:03d}", maintenance_type=["preventive","inspection","corrective"][i%3], status="completed" if i < 12 else "scheduled", scheduled_at=scheduled, completed_at=scheduled+timedelta(hours=3) if i<12 else None, notes="Seeded maintenance activity for command-centre demonstration."))

        incident_defs = [
            ("INCIDENT-2026-001","COKE-01","gas_hot_work","CRITICAL","CLOSED",82,0.94),
            ("INCIDENT-2026-002","VESSEL-01","confined_space","EMERGENCY","CLOSED",91,0.96),
            ("INCIDENT-2026-003","BOILER-01","boiler_overpressure","HIGH","CONTAINED",63,0.88),
            ("INCIDENT-2026-004","TANK-FARM-01","fire_smoke","CRITICAL","ACKNOWLEDGED",79,0.92),
            ("INCIDENT-2026-005","COMP-01","unsafe_restart","HIGH","ACTIVE",58,0.86),
        ]
        for i,(iid,zid,itype,severity,status,score,confidence) in enumerate(incident_defs):
            detected=now-timedelta(days=8-i,hours=i)
            db.add(Incident(id=iid,zone_id=zid,incident_type=itype,severity=severity,status=status,risk_score=score,confidence=confidence,detected_at=detected,closed_at=detected+timedelta(minutes=42) if status=="CLOSED" else None))
            for step,(etype,msg) in enumerate([("DETECTED","Abnormal condition detected"),("VALIDATED","Multi-agent evidence validated"),("RESPONSE","Emergency actions initiated"),("ACCOUNTING","Worker accounting updated")]):
                db.add(IncidentTimeline(incident_id=iid,timestamp=detected+timedelta(minutes=step*4),event_type=etype,message=msg,details={"step":step+1}))
            for a,atype in enumerate(["acknowledge_alarm","suspend_permit","isolate_equipment","start_evacuation"]):
                db.add(EmergencyAction(id=f"EA-{i+1:02d}-{a+1:02d}",incident_id=iid,action_type=atype,status="COMPLETED" if status=="CLOSED" else "AWAITING_APPROVAL",requires_approval=atype in {"suspend_permit","isolate_equipment"},initiated_by="simulation",approved_by="safety" if status=="CLOSED" else None,evidence={"simulation":True}))

        for i in range(10):
            db.add(ComplianceFinding(id=f"CF-{i+1:03d}",zone_id=ZONE_DEFS[i%len(ZONE_DEFS)][0],title=["Inspection overdue","Permit documentation incomplete","Emergency light test pending","PPE observation"][i%4],severity=["CAUTION","HIGH","CRITICAL"][i%3],status="resolved" if i<3 else "open",corrective_action="Assign owner, verify control and upload closure evidence."))

        for i in range(18):
            zone_id=ZONE_DEFS[i%len(ZONE_DEFS)][0]
            dtype=["smoke","fire","ppe_violation","restricted_entry","worker_count"][i%5]
            db.add(VisionDetection(camera_id=f"CCTV-{(i%12)+1:02d}",zone_id=zone_id,timestamp=now-timedelta(minutes=i*11),detection_type=dtype,confidence=round(.62+(i%7)*.05,2),details={"bounding_boxes":1+(i%4),"simulated":True}))

        for i in range(30):
            db.add(WorkerLocation(worker_id=f"WORKER-{i+1:03d}",zone_id=ZONE_DEFS[i%len(ZONE_DEFS)][0],timestamp=now-timedelta(minutes=i%9),x=float((i*3)%14),y=float((i*5)%14),z=0))

        for i in range(8):
            db.add(Alert(id=f"ALERT-{i+1:03d}",zone_id=ZONE_DEFS[i%len(ZONE_DEFS)][0],alert_type=["gas","fire","equipment","permit"][i%4],severity=["CAUTION","HIGH","CRITICAL","EMERGENCY"][i%4],status="active" if i>2 else "closed",message="Seeded operational alert for analytics and reporting."))


    await db.commit()
