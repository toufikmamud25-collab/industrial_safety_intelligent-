import os
os.environ["DATABASE_URL"]="sqlite+aiosqlite:///./test_industrial_safety_phase2.db"
import pytest
from app.simulation.engine import SimulationEngine

@pytest.mark.asyncio
async def test_gas_hot_work_correlated_emergency():
    engine=SimulationEngine()
    await engine.configure("gas_hot_work",seed=7)
    engine.state.running=False
    for _ in range(45):
        await engine.step()
        if engine.state.active_incident_id:
            break
    s=engine.state
    assert s.sensors["CH4-COKE-01"].value>.5
    assert s.equipment["VENT-COKE-01"].health<50
    assert s.permits["PTW-104"].status=="ACTIVE"
    assert sum(w.exposed for w in s.workers.values())>=4
    assert "GAS-HOTWORK-CRITICAL" in s.agent_decisions[-1]["rules_triggered"]
    assert s.active_incident_id is not None

@pytest.mark.asyncio
@pytest.mark.parametrize("scenario,rule",[
    ("confined_space","CONFINED-SPACE-OXYGEN-DEFICIENCY"),
    ("boiler_pressure","BOILER-OVERPRESSURE"),
    ("fire_smoke","FIRE-OCCUPIED-ZONE"),
    ("shift_handover","RESTART-DURING-MAINTENANCE-ISOLATION"),
])
async def test_all_incident_scenarios_trigger(scenario,rule):
    engine=SimulationEngine();await engine.configure(scenario,seed=11);engine.state.running=False
    for _ in range(55):
        await engine.step()
        if engine.state.active_incident_id:break
    assert engine.state.active_incident_id is not None
    assert any(rule in d["rules_triggered"] for d in engine.state.agent_decisions)

@pytest.mark.asyncio
async def test_manual_emergency_actions():
    engine=SimulationEngine();await engine.configure("fire_smoke");engine.state.running=False
    for _ in range(30):
        await engine.step()
        if engine.state.active_incident_id:break
    await engine.action("acknowledge")
    await engine.action("evacuate")
    assert engine.state.emergency["acknowledged"] is True
    assert engine.state.emergency["evacuation_started"] is True
