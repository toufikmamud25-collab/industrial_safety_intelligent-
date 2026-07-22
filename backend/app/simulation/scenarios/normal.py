from .base import Scenario
class NormalOperationScenario(Scenario):
    name="normal_operation"
    def apply(self,s,rng):s.stage="NORMAL";return []
