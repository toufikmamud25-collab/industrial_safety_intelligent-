from .base import Scenario
from app.simulation.events import SimulationEvent
class GasHotWorkScenario(Scenario):
 name="gas_hot_work"
 def apply(self,s,rng):
  t=s.tick;ev=[];ch4=s.sensors["CH4-COKE-01"];flow=s.sensors["FLOW-VENT-01"];fan=s.equipment["VENT-COKE-01"];permit=s.permits["PTW-104"];vision=s.vision["CCTV-08"]
  if t<8:s.stage="NORMAL_BASELINE"
  elif t<18:
   s.stage="VENTILATION_DEGRADATION";fan.health=max(42,90-(t-7)*4.2);fan.operating_state="DEGRADED";fan.failure_probability=min(.75,(100-fan.health)/75);flow.value=max(35,fan.health-3);ch4.value+=.060
   if self.once(s,"fan_degraded"):ev.append(SimulationEvent("equipment_update",{"equipment_id":fan.id,"message":"Ventilation health is declining"},"CAUTION","COKE-01",fan.id))
  elif t<28:
   s.stage="UNSAFE_OVERLAP";permit.status="ACTIVE";permit.risk_score=min(82,40+(t-18)*4);ch4.value+=.035
   for i,w in enumerate(s.workers.values()):
    if i<4:w.zone_id="COKE-01";w.x=13+i;w.y=20;w.exposed=True;w.exposure_seconds+=1
   if self.once(s,"hotwork_overlap"):ev.append(SimulationEvent("permit_update",{"permit_id":permit.id,"message":"Hot-work permit active while methane rises"},"HIGH","COKE-01",permit.id))
  else:
   s.stage="VISION_CONFIRMATION";ch4.value+=.075;vision.smoke_confidence=min(.94,.55+(t-28)*.04);vision.worker_count=4;s.zones["COKE-01"].smoke_level=min(1,(t-28)*.08);s.zones["COKE-01"].gas_cloud_radius=min(18,(t-20)*.7)
   if self.once(s,"smoke"):ev.append(SimulationEvent("vision_detection",{"camera_id":"CCTV-08","detection":"smoke","confidence":vision.smoke_confidence},"CRITICAL","COKE-01","CCTV-08"))
  ch4.anomaly_score=min(.99,max(.05,(ch4.value-.1)*1.4));return ev
