from __future__ import annotations
from app.simulation.models import *

ZONES=[
("COKE-01","Coke Oven Battery",12,18),("BF-01","Blast Furnace",34,18),("BOILER-01","Boiler Unit",56,18),
("GAS-01","Gas Storage Area",78,18),("TANK-01","Chemical Tank Farm",78,48),("COMP-01","Compressor Station",56,48),
("WORKSHOP-01","Maintenance Workshop",34,48),("VESSEL-01","Confined-Space Vessel",12,48),
("CONTROL-01","Control Room",40,78),("ASSEMBLY-01","Worker Assembly Area",72,78)]

def create_initial_state(seed:int=42)->SimulationState:
    s=SimulationState(seed=seed)
    for zid,name,x,y in ZONES:s.zones[zid]=ZoneState(zid,name,x,y)
    defs=[
("CH4-COKE-01","COKE-01","methane",0.08,"%",0,0.5,None,0.35,None,0.7),
("TEMP-COKE-01","COKE-01","temperature",42,"°C",0,70,None,60,None,85),
("PRESS-BOILER-01","BOILER-01","pressure",42,"bar",0,60,None,55,None,65),
("TEMP-BOILER-01","BOILER-01","temperature",238,"°C",0,300,None,285,None,320),
("O2-VESSEL-01","VESSEL-01","oxygen",20.8,"%",19.5,23.5,19.5,None,18.0,None),
("CO-VESSEL-01","VESSEL-01","carbon_monoxide",4,"ppm",0,25,None,25,None,50),
("VIB-COMP-01","COMP-01","vibration",2.4,"mm/s",0,4.5,None,4.5,None,7.1),
("FLOW-VENT-01","COKE-01","air_flow",92,"%",70,100,70,None,45,None),
("TEMP-TANK-01","TANK-01","temperature",31,"°C",0,45,None,45,None,60)]
    for d in defs:s.sensors[d[0]]=SensorState(*d)
    eq=[
("VENT-COKE-01","COKE-01","Ventilation Fan","fan",90),
("COKE-OVEN-01","COKE-01","Coke Oven","furnace",84),
("FURNACE-BF-01","BF-01","Blast Furnace","furnace",92),
("BOILER-MAIN-01","BOILER-01","Main Boiler","boiler",82),
("RELIEF-BOILER-01","BOILER-01","Pressure Relief Valve","valve",76),
("COMP-MAIN-01","COMP-01","Main Compressor","compressor",86),
("PUMP-TANK-01","TANK-01","Chemical Transfer Pump","pump",88),
("VESSEL-ENTRY-01","VESSEL-01","Confined-Space Vessel","vessel",94)]
    for e in eq:s.equipment[e[0]]=EquipmentState(*e)
    route=["COKE-01","BOILER-01","WORKSHOP-01","BF-01","COMP-01"]
    for i in range(1,31):
        zid=route[(i-1)%len(route)]; z=s.zones[zid]
        s.workers[f"WORKER-{i:03d}"]=WorkerState(f"WORKER-{i:03d}",f"Worker {i:02d}","Technician" if i%3 else "Operator",zid,z.x+(i%4),z.y+(i%3))
    s.permits["PTW-104"]=PermitState("PTW-104","HOT_WORK","COKE-01")
    s.permits["PTW-205"]=PermitState("PTW-205","CONFINED_SPACE","VESSEL-01")
    s.permits["PTW-310"]=PermitState("PTW-310","MAINTENANCE","BOILER-01")
    for i,(cid,zid) in enumerate([("CCTV-08","COKE-01"),("CCTV-12","VESSEL-01"),("CCTV-16","BOILER-01")]):s.vision[cid]=VisionState(cid,zid)
    s.emergency={"acknowledged":False,"permit_suspended":False,"equipment_isolated":False,"evacuation_started":False,
      "workers_exposed":0,"workers_evacuated":0,"missing_workers":0,"team_status":"STANDBY","actions":[]}
    s.timeline.append({"tick":0,"simulation_time":0,"severity":"NORMAL","message":"Plant initialized in normal operation","event_type":"incident_timeline_update"})
    return s
