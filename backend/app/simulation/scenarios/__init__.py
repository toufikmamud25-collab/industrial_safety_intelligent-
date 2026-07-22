from .normal import NormalOperationScenario
from .gas_hot_work import GasHotWorkScenario
from .confined_space import ConfinedSpaceScenario
from .boiler import BoilerPressureScenario
from .fire import FireSmokeScenario
from .shift_handover import ShiftHandoverScenario
SCENARIOS={x.name:x for x in [NormalOperationScenario(),GasHotWorkScenario(),ConfinedSpaceScenario(),BoilerPressureScenario(),FireSmokeScenario(),ShiftHandoverScenario()]}
