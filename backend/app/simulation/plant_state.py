from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any
import copy

def now_iso(): return datetime.now(timezone.utc).isoformat()

ZONES = [
    ("COKE-01","Coke Oven Battery",10,18),("BF-01","Blast Furnace",32,17),
    ("BOILER-01","Boiler Unit",54,17),("GAS-01","Gas Storage Area",76,16),
    ("TANK-01","Chemical Tank Farm",72,47),("COMP-01","Compressor Station",52,47),
    ("WORKSHOP-01","Maintenance Workshop",29,49),("VESSEL-01","Confined-Space Vessel",10,49),
    ("CONTROL-01","Control Room",40,76),("ASSEMBLY-01","Worker Assembly Area",70,78),
]

@dataclass
class PlantState:
    tick: int = 0
    running: bool = True
    speed: float = 1.0
    scenario: str = "normal"
    stage: int = 0
    auto_response: bool = True
    plant_risk: float = 12.0
    severity: str = "NORMAL"
    emergency_active: bool = False
    incident_id: str | None = None
    sensors: dict[str, dict] = field(default_factory=dict)
    equipment: dict[str, dict] = field(default_factory=dict)
    workers: dict[str, dict] = field(default_factory=dict)
    permits: dict[str, dict] = field(default_factory=dict)
    zones: dict[str, dict] = field(default_factory=dict)
    timeline: list[dict] = field(default_factory=list)
    agent_decisions: list[dict] = field(default_factory=list)
    emergency: dict = field(default_factory=dict)

    def snapshot(self):
        return copy.deepcopy(asdict(self))

def initial_state() -> PlantState:
    s=PlantState()
    for zid,name,x,y in ZONES:
        s.zones[zid]={"id":zid,"name":name,"x":x,"y":y,"risk":10,"severity":"NORMAL","status":"online"}
    sensor_defs=[
        ("CH4-COKE-01","COKE-01","methane",0.08,"%"),("TEMP-COKE-01","COKE-01","temperature",42,"°C"),
        ("PRESS-BOILER-01","BOILER-01","pressure",42,"bar"),("TEMP-BOILER-01","BOILER-01","temperature",238,"°C"),
        ("O2-VESSEL-01","VESSEL-01","oxygen",20.8,"%"),("CO-VESSEL-01","VESSEL-01","carbon_monoxide",4,"ppm"),
        ("VIB-COMP-01","COMP-01","vibration",2.4,"mm/s"),("TEMP-TANK-01","TANK-01","temperature",31,"°C"),
    ]
    for sid,zid,kind,val,unit in sensor_defs:
        s.sensors[sid]={"id":sid,"zone_id":zid,"type":kind,"value":val,"unit":unit,"trend":"stable","anomaly_score":0.05,"status":"online","history":[]}
    equipments=[
        ("VENT-COKE-01","COKE-01","Ventilation Fan",88),("FURNACE-BF-01","BF-01","Blast Furnace",91),
        ("BOILER-MAIN-01","BOILER-01","Boiler",78),("RELIEF-BOILER-01","BOILER-01","Relief Valve",72),
        ("COMP-MAIN-01","COMP-01","Compressor",84),("PUMP-TANK-01","TANK-01","Chemical Pump",87),
        ("VESSEL-ENTRY-01","VESSEL-01","Confined Space Vessel",95),("COKE-OVEN-01","COKE-01","Coke Oven",82),
    ]
    for eid,zid,name,health in equipments:
        s.equipment[eid]={"id":eid,"zone_id":zid,"name":name,"health":health,"state":"RUNNING","failure_probability":round((100-health)/140,2),"maintenance_overdue":False}
    for i in range(1,13):
        zid="COKE-01" if i<=4 else ("BOILER-01" if i<=7 else "WORKSHOP-01")
        base=s.zones[zid]
        s.workers[f"WORKER-{i:03d}"]={"id":f"WORKER-{i:03d}","name":f"Worker {i:02d}","zone_id":zid,"x":base['x']+(i%3)*2,"y":base['y']+(i%2)*2,"ppe":True,"authorized":True,"exposed":False,"evacuation_status":"NONE"}
    s.permits["PTW-104"]={"id":"PTW-104","type":"HOT_WORK","zone_id":"COKE-01","status":"INACTIVE","valid":True,"expires_in":240,"risk_score":8}
    s.permits["PTW-205"]={"id":"PTW-205","type":"CONFINED_SPACE","zone_id":"VESSEL-01","status":"INACTIVE","valid":True,"expires_in":180,"risk_score":5}
    s.emergency={"acknowledged":False,"permit_suspended":False,"equipment_isolated":False,"evacuation_started":False,"workers_exposed":0,"workers_evacuated":0,"missing_workers":0,"actions":[]}
    s.timeline.append({"timestamp":now_iso(),"message":"Plant simulation initialized in normal operation","severity":"NORMAL"})
    return s
