from __future__ import annotations
from typing import Any
from app.simulation.models import SimulationState

WEIGHTS={"sensor":.25,"equipment":.14,"permit":.15,"vision":.14,"worker":.13,"shift":.08,"compliance":.06,"incident_pattern":.05}
ORDER={"NORMAL":0,"CAUTION":1,"HIGH":2,"CRITICAL":3,"EMERGENCY":4}

def classify(score:float)->str:
    if score>=85:return "EMERGENCY"
    if score>=65:return "CRITICAL"
    if score>=45:return "HIGH"
    if score>=25:return "CAUTION"
    return "NORMAL"

class RiskEvaluator:
    def evaluate(self,state:SimulationState,decisions:list[dict[str,Any]])->dict[str,Any]:
        scores={d["agent_id"]:float(d["score"]) for d in decisions}
        confidences=[float(d["confidence"]) for d in decisions] or [.75]
        base=sum(scores.get(k,0)*w for k,w in WEIGHTS.items())
        temporal_bonus=self._temporal_bonus(state)
        spatial_bonus=self._spatial_bonus(state)
        rules,reasons,compound_bonus,min_severity,actions,primary_zone=self._compound_rules(state)
        mitigation=self._mitigation_credit(state)
        score=max(0,min(100,base+temporal_bonus+spatial_bonus+compound_bonus-mitigation))
        sev=classify(score)
        if min_severity and ORDER[sev]<ORDER[min_severity]:
            sev=min_severity;score=max(score,85 if sev=="EMERGENCY" else 65)
        agreement=self._agreement(scores)
        freshness=sum(1 for s in state.sensors.values() if s.status=="online")/max(1,len(state.sensors))
        confidence=min(.99,sum(confidences)/len(confidences)*.7+agreement*.15+freshness*.15)
        return {
            "assessment_id":f"RISK-{state.tick:06d}","tick":state.tick,"scenario":state.scenario,
            "agent_scores":{k:round(v,1) for k,v in scores.items()},
            "agent_confidences":{d["agent_id"]:d["confidence"] for d in decisions},
            "base_score":round(base,1),"temporal_bonus":round(temporal_bonus,1),"spatial_bonus":round(spatial_bonus,1),
            "compound_bonus":round(compound_bonus,1),"mitigation_credit":round(mitigation,1),"final_score":round(score,1),
            "severity":sev,"confidence":round(confidence,2),"rules_triggered":rules,"reasons":reasons,
            "recommended_actions":actions or ["Continue monitoring"],"primary_zone":primary_zone,
            "participating_agents":[d["agent_id"] for d in decisions],"calculation":{
                "weights":WEIGHTS,"formula":"weighted agents + temporal + spatial + compound - mitigation","override":min_severity
            }
        }
    def _temporal_bonus(self,s):
        bonus=0
        for x in s.sensors.values():
            if x.trend in ("increasing","decreasing") and abs(x.rate_of_change)>.1:bonus+=2
            if len(x.history)>=5 and all(h.get("value",x.value)>=x.warning_max for h in x.history[-5:] if x.warning_max is not None):bonus+=3
        return min(15,bonus)
    def _spatial_bonus(self,s):
        exposed=sum(1 for w in s.workers.values() if w.exposed)
        occupied_hazard=sum(1 for z in s.zones.values() if z.risk_score>=45 and any(w.zone_id==z.id for w in s.workers.values()))
        return min(15,exposed*1.5+occupied_hazard*3)
    def _mitigation_credit(self,s):
        credit=0
        if s.emergency.get("permit_suspended"):credit+=4
        if s.emergency.get("equipment_isolated"):credit+=5
        if s.emergency.get("evacuation_started"):credit+=4
        return credit
    def _agreement(self,scores):
        high=sum(1 for v in scores.values() if v>=45)
        return min(1,high/max(1,len(scores))*1.5)
    def _compound_rules(self,s):
        rules=[];reasons=[];bonus=0.;minimum=None;actions=[];zone="COKE-01"
        ch4=s.sensors["CH4-COKE-01"];fan=s.equipment["VENT-COKE-01"];hot=s.permits["PTW-104"]
        coke_workers=sum(1 for w in s.workers.values() if w.zone_id=="COKE-01" and w.exposed)
        if ch4.value>.5 and ch4.trend=="increasing" and hot.status=="ACTIVE" and coke_workers>0 and fan.health<50:
            rules.append("GAS-HOTWORK-CRITICAL");bonus+=40;minimum="CRITICAL";zone="COKE-01"
            reasons += [f"Methane {ch4.value:.2f}% and increasing","Hot-work permit PTW-104 active",f"{coke_workers} workers exposed",f"Ventilation health {fan.health:.0f}%"]
            actions += ["Suspend hot-work permit","Evacuate exposed workers","Isolate ignition sources","Restore ventilation"]
        o2=s.sensors["O2-VESSEL-01"];co=s.sensors["CO-VESSEL-01"];cp=s.permits["PTW-205"]
        vessel_workers=sum(1 for w in s.workers.values() if w.zone_id=="VESSEL-01" and w.exposed)
        if o2.value<19.5 and cp.status=="ACTIVE" and vessel_workers>0:
            rules.append("CONFINED-SPACE-OXYGEN-DEFICIENCY");bonus+=45;minimum="CRITICAL";zone="VESSEL-01"
            reasons += [f"Oxygen {o2.value:.1f}%",f"CO {co.value:.0f} ppm","Confined-space permit active","Workers present without safe atmosphere"]
            actions += ["Stop confined-space entry","Start rescue readiness","Ventilate vessel","Account for entrants"]
        bp=s.sensors["PRESS-BOILER-01"];relief=s.equipment["RELIEF-BOILER-01"]
        if bp.value>60 and relief.health<50:
            rules.append("BOILER-OVERPRESSURE");bonus+=42;minimum="CRITICAL";zone="BOILER-01"
            reasons += [f"Boiler pressure {bp.value:.1f} bar",f"Relief valve health {relief.health:.0f}%","Maintenance overdue"]
            actions += ["Reduce boiler load","Prepare controlled shutdown","Inspect relief system"]
        v=s.vision["CCTV-08"]
        fire_workers=sum(1 for w in s.workers.values() if w.zone_id==v.zone_id and w.exposed)
        if v.smoke_confidence>.65 and s.sensors["TEMP-COKE-01"].trend=="increasing" and fire_workers>0:
            rules.append("FIRE-OCCUPIED-ZONE");bonus+=50;minimum="EMERGENCY";zone=v.zone_id
            reasons += [f"Smoke confidence {v.smoke_confidence:.2f}","Temperature rising",f"{fire_workers} workers remain in zone"]
            actions += ["Raise fire alarm","Evacuate occupied zone","Dispatch fire response","Preserve CCTV evidence"]
        if s.scenario=="shift_handover" and s.equipment["COKE-OVEN-01"].operating_state=="RESTART_COMMAND_WITH_ISOLATION":
            rules.append("RESTART-DURING-MAINTENANCE-ISOLATION");bonus+=48;minimum="CRITICAL";zone="COKE-01"
            reasons += ["Incomplete shift handover","Maintenance isolation not acknowledged","Unsafe restart command"]
            actions += ["Block restart command","Verify isolation","Brief incoming operator"]
        if s.zones.get(zone) and s.zones[zone].exits_blocked and any("FIRE" in r for r in rules):
            rules.append("FIRE-BLOCKED-EXIT");bonus+=20;minimum="EMERGENCY";reasons.append("Primary emergency exit is blocked");actions.append("Redirect evacuation to alternate exit")
        return rules,reasons,bonus,minimum,list(dict.fromkeys(actions)),zone
