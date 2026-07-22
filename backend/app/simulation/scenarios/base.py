from __future__ import annotations
from abc import ABC,abstractmethod
import random
from app.simulation.models import SimulationState
from app.simulation.events import SimulationEvent
class Scenario(ABC):
    name:str
    @abstractmethod
    def apply(self,s:SimulationState,rng:random.Random)->list[SimulationEvent]:...
    def once(self,s:SimulationState,key:str)->bool:
        marker=f"scenario_event:{self.name}:{key}"
        if s.injections.get(marker):return False
        s.injections[marker]=True;return True
