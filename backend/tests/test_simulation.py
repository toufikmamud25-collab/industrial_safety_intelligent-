import pytest
from app.simulation.engine import SimulationEngine

@pytest.mark.asyncio
async def test_gas_hot_work_triggers_compound_emergency():
    engine=SimulationEngine();await engine.configure("gas_hot_work",seed=42);engine.state.running=False
    for _ in range(50):
        await engine.step()
        if engine.state.active_incident_id:break
    assert engine.state.active_incident_id is not None
    assert engine.state.severity in ("CRITICAL","EMERGENCY")
    assert "GAS-HOTWORK-CRITICAL" in engine.state.agent_decisions[-1]["rules_triggered"]
