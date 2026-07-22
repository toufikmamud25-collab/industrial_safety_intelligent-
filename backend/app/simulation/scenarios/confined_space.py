from .base import Scenario
from app.simulation.events import SimulationEvent
class ConfinedSpaceScenario(Scenario):
 name="confined_space"
 def apply(self,s,rng):
  t=s.tick;o2=s.sensors["O2-VESSEL-01"];co=s.sensors["CO-VESSEL-01"];p=s.permits["PTW-205"];ev=[]
  s.stage="ENTRY" if t<8 else "ATMOSPHERE_DEGRADATION" if t<20 else "SUPERVISOR_FAILURE"
  p.status="ACTIVE";o2.value=max(15.8,o2.value-.11);co.value=min(95,co.value+1.9)
  if t>12:p.valid=False;p.approvals_complete=False;p.risk_score=min(95,p.risk_score+4)
  for i,w in enumerate(s.workers.values()):
   if i<2:w.zone_id="VESSEL-01";w.x=12+i;w.y=49;w.exposed=True;w.exposure_seconds+=1
  if t==13:ev.append(SimulationEvent("permit_update",{"permit_id":p.id,"message":"Standby supervisor validation missing"},"CRITICAL","VESSEL-01",p.id))
  return ev
