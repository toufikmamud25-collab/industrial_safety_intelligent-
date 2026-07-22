from .base import Scenario
from app.simulation.events import SimulationEvent
class BoilerPressureScenario(Scenario):
 name="boiler_pressure"
 def apply(self,s,rng):
  t=s.tick;p=s.sensors["PRESS-BOILER-01"];temp=s.sensors["TEMP-BOILER-01"];b=s.equipment["BOILER-MAIN-01"];rv=s.equipment["RELIEF-BOILER-01"]
  s.stage="PRESSURE_RISE" if t<12 else "RELIEF_DEGRADATION" if t<24 else "OVERPRESSURE"
  p.value+=2.0+(100-rv.health)*.025;temp.value+=1.25;b.health=max(38,b.health-.8);rv.health=max(30,rv.health-1.6);rv.maintenance_overdue=True
  b.failure_probability=min(.96,(p.value-45)/24+(100-b.health)/180);b.remaining_useful_life_hours=max(12,b.remaining_useful_life_hours-18)
  return [SimulationEvent("equipment_update",{"equipment_id":rv.id,"health":rv.health},"HIGH","BOILER-01",rv.id)] if t==12 else []
