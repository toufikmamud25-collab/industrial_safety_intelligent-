from .base import Scenario
from app.simulation.events import SimulationEvent
class FireSmokeScenario(Scenario):
 name="fire_smoke"
 def apply(self,s,rng):
  t=s.tick;temp=s.sensors["TEMP-COKE-01"];v=s.vision["CCTV-08"];z=s.zones["COKE-01"]
  s.stage="HEAT_RISE" if t<8 else "SMOKE_DETECTED" if t<16 else "CONFIRMED_FIRE"
  temp.value+=2.4;v.smoke_confidence=min(.98,max(0,(t-5)*.07));v.fire_confidence=min(.96,max(0,(t-12)*.08));z.smoke_level=min(1,t*.055)
  for i,w in enumerate(s.workers.values()):
   if i<3:w.zone_id="COKE-01";w.exposed=True;w.exposure_seconds+=1
  if t==8:return [SimulationEvent("vision_detection",{"camera_id":"CCTV-08","detection":"smoke","confidence":v.smoke_confidence},"HIGH","COKE-01","CCTV-08")]
  if t==16:return [SimulationEvent("vision_detection",{"camera_id":"CCTV-08","detection":"fire","confidence":v.fire_confidence},"CRITICAL","COKE-01","CCTV-08")]
  return []
