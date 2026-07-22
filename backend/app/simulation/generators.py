from __future__ import annotations
import math,random
from app.simulation.models import SimulationState

def bounded_drift(value:float,baseline:float,noise:float,rng:random.Random,reversion:float=.12)->float:
    return value+(baseline-value)*reversion+rng.uniform(-noise,noise)

def update_normal_correlations(s:SimulationState,rng:random.Random)->None:
    ch4=s.sensors["CH4-COKE-01"]
    if s.scenario == "normal_operation" or s.tick < 8:
        ch4.value=max(.04,min(.14,bounded_drift(ch4.value,.08,.006,rng)))
    flow=s.sensors["FLOW-VENT-01"]; fan=s.equipment["VENT-COKE-01"]
    flow.value=max(0,min(100,fan.health+rng.uniform(-2,2)))
    vib=s.sensors["VIB-COMP-01"]; comp=s.equipment["COMP-MAIN-01"]
    vib.value=max(.5,bounded_drift(vib.value,2.2+(100-comp.health)*.025,.08,rng))
    temp=s.sensors["TEMP-BOILER-01"]; pressure=s.sensors["PRESS-BOILER-01"]
    if s.scenario != "boiler_pressure":
        temp.value=bounded_drift(temp.value,238,.6,rng); pressure.value=bounded_drift(pressure.value,42,.25,rng)

def move_workers_logically(s:SimulationState)->None:
    if s.emergency.get("evacuation_started"):return
    zone_cycle=["COKE-01","BF-01","BOILER-01","COMP-01","WORKSHOP-01"]
    for idx,w in enumerate(s.workers.values()):
        if s.tick%18==idx%18:
            target=zone_cycle[(zone_cycle.index(w.zone_id)+1)%len(zone_cycle)] if w.zone_id in zone_cycle else zone_cycle[0]
            z=s.zones[target]; w.target_x=z.x+(idx%4);w.target_y=z.y+(idx%3)
        if w.target_x is not None:
            dx=w.target_x-w.x;dy=w.target_y-w.y;dist=max(.001,math.hypot(dx,dy))
            step=min(.55,dist);w.x+=dx/dist*step;w.y+=dy/dist*step;w.last_movement_tick=s.tick
            if dist<.7:
                nearest=min(s.zones.values(),key=lambda z:math.hypot(z.x-w.x,z.y-w.y));w.zone_id=nearest.id;w.target_x=w.target_y=None

def record_sensor_history(s:SimulationState)->None:
    for sensor in s.sensors.values():
        old=sensor.history[-1]["value"] if sensor.history else sensor.value
        sensor.rate_of_change=round(sensor.value-old,4)
        sensor.trend="increasing" if sensor.rate_of_change>.01 else "decreasing" if sensor.rate_of_change<-.01 else "stable"
        sensor.history.append({"tick":s.tick,"simulation_time":s.simulation_time_seconds,"value":round(sensor.value,4)})
        sensor.history=sensor.history[-120:]
