from .base import Scenario
from app.simulation.events import SimulationEvent
class ShiftHandoverScenario(Scenario):
 name="shift_handover"
 def apply(self,s,rng):
  t=s.tick;e=s.equipment["COKE-OVEN-01"];p=s.permits["PTW-104"]
  s.stage="INCOMPLETE_HANDOVER" if t<10 else "UNACKNOWLEDGED_ISOLATION" if t<18 else "UNSAFE_RESTART"
  p.status="ACTIVE";p.valid=False;p.risk_score=min(90,15+t*3)
  if t>=18:e.operating_state="RESTART_COMMAND_WITH_ISOLATION";e.isolated=True;e.health=max(48,e.health-2)
  return [SimulationEvent("equipment_update",{"equipment_id":e.id,"message":"Restart command issued while maintenance isolation remains active"},"CRITICAL","COKE-01",e.id)] if t==18 else []
