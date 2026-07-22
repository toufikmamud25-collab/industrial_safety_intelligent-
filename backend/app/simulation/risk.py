from __future__ import annotations
from typing import Any
from app.simulation.models import SimulationState

def severity(score:float)->str:
 return "EMERGENCY" if score>=85 else "CRITICAL" if score>=65 else "HIGH" if score>=45 else "CAUTION" if score>=25 else "NORMAL"

def evaluate(s:SimulationState)->dict[str,Any]:
 scores={"sensor":0.,"equipment":0.,"permit":0.,"vision":0.,"worker":0.,"shift":0.};reasons=[];rules=[]
 ch4=s.sensors["CH4-COKE-01"];o2=s.sensors["O2-VESSEL-01"];co=s.sensors["CO-VESSEL-01"];bp=s.sensors["PRESS-BOILER-01"]
 scores["sensor"]=min(100,max(ch4.value/0.7*100,(19.5-o2.value)*40,co.value/50*100,bp.value/65*100-50))
 degraded=min(e.health for e in s.equipment.values());scores["equipment"]=100-degraded
 active=[p for p in s.permits.values() if p.status=="ACTIVE"];scores["permit"]=max([p.risk_score for p in active] or [0])
 scores["vision"]=max([max(v.smoke_confidence,v.fire_confidence)*100 for v in s.vision.values()] or [0])
 exposed=sum(w.exposed for w in s.workers.values());scores["worker"]=min(100,exposed*18)
 if s.scenario=="shift_handover":scores["shift"]=70 if s.tick>=10 else 35
 weighted=scores["sensor"]*.28+scores["equipment"]*.16+scores["permit"]*.16+scores["vision"]*.16+scores["worker"]*.14+scores["shift"]*.10
 bonus=0;min_sev=None
 fan=s.equipment["VENT-COKE-01"];hot=s.permits["PTW-104"]
 if ch4.value>.5 and ch4.trend=="increasing" and hot.status=="ACTIVE" and exposed>0 and fan.health<50:
  rules.append("GAS-HOTWORK-CRITICAL");bonus+=40;min_sev="CRITICAL";reasons += [f"Methane {ch4.value:.2f}% and increasing","Hot-work permit PTW-104 active",f"{exposed} workers exposed",f"Ventilation health {fan.health:.0f}%"]
 if o2.value<19.5 and s.permits["PTW-205"].status=="ACTIVE" and exposed>0:
  rules.append("CONFINED-SPACE-OXYGEN-DEFICIENCY");bonus+=45;min_sev="CRITICAL";reasons += [f"Oxygen {o2.value:.1f}%",f"CO {co.value:.0f} ppm","Confined-space permit validation failed"]
 if bp.value>60 and s.equipment["RELIEF-BOILER-01"].health<50:
  rules.append("BOILER-OVERPRESSURE");bonus+=42;min_sev="CRITICAL";reasons += [f"Boiler pressure {bp.value:.1f} bar","Relief valve degraded and maintenance overdue"]
 v=s.vision["CCTV-08"]
 if v.smoke_confidence>.65 and s.sensors["TEMP-COKE-01"].trend=="increasing" and exposed>0:
  rules.append("FIRE-OCCUPIED-ZONE");bonus+=50;min_sev="EMERGENCY";reasons += ["CCTV smoke confirmed","Temperature rising","Workers remain in zone"]
 if s.scenario=="shift_handover" and s.equipment["COKE-OVEN-01"].operating_state=="RESTART_COMMAND_WITH_ISOLATION":
  rules.append("RESTART-DURING-MAINTENANCE-ISOLATION");bonus+=48;min_sev="CRITICAL";reasons += ["Incomplete handover","Maintenance isolation not acknowledged","Unsafe restart command"]
 score=min(100,weighted+bonus);sev=severity(score)
 order={"NORMAL":0,"CAUTION":1,"HIGH":2,"CRITICAL":3,"EMERGENCY":4}
 if min_sev and order[sev]<order[min_sev]:sev=min_sev;score=max(score,65 if min_sev=="CRITICAL" else 85)
 confidence=min(.99,.72+len(rules)*.09+sum(v.status=="online" for v in s.sensors.values())/len(s.sensors)*.08)
 return {"tick":s.tick,"agent_scores":{k:round(v,1) for k,v in scores.items()},"base_score":round(weighted,1),"compound_bonus":bonus,"final_score":round(score,1),"severity":sev,"confidence":round(confidence,2),"rules_triggered":rules,"reasons":reasons,"participating_agents":[k for k,v in scores.items() if v>0]}
