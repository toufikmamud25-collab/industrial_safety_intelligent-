import os
os.environ["DATABASE_URL"]="sqlite+aiosqlite:///./test_industrial_safety_phase3.db"
import pytest
from app.simulation.engine import SimulationEngine
from app.agents.coordinator import AgentCoordinator

@pytest.mark.asyncio
async def test_all_ten_agents_and_explainable_fusion():
    engine=SimulationEngine();await engine.configure("gas_hot_work",seed=17);engine.state.running=False
    for _ in range(50):
        await engine.step()
        if engine.state.active_incident_id:break
    assessment=engine.state.agent_decisions[-1]
    agent_ids={d["agent_id"] for d in assessment["agents"]}
    assert {"sensor","equipment","permit","vision","worker","shift","compliance","incident_pattern"}.issubset(agent_ids)
    assert "GAS-HOTWORK-CRITICAL" in assessment["rules_triggered"]
    assert assessment["calculation"]["formula"]
    assert assessment["recommended_actions"]
    assert assessment["confidence"]>=0.75
    assert engine.state.emergency["human_approval_mode"] is True
    assert len(engine.state.emergency["recommended_actions"])>=7

@pytest.mark.asyncio
async def test_agent_can_be_disabled():
    engine=SimulationEngine();await engine.configure("normal_operation",seed=3);engine.state.running=False
    engine.state.enabled_agents["vision"]=False
    await engine.step()
    assert "vision" not in engine.state.agent_decisions[-1]["participating_agents"]

@pytest.mark.asyncio
async def test_fire_blocked_exit_compound_override():
    engine=SimulationEngine();await engine.configure("fire_smoke",seed=4);engine.state.running=False
    engine.state.zones["COKE-01"].exits_blocked=True
    for _ in range(40):
        await engine.step()
        if "FIRE-BLOCKED-EXIT" in engine.state.agent_decisions[-1]["rules_triggered"]:break
    assessment=engine.state.agent_decisions[-1]
    assert "FIRE-OCCUPIED-ZONE" in assessment["rules_triggered"]
    assert "FIRE-BLOCKED-EXIT" in assessment["rules_triggered"]
    assert assessment["severity"]=="EMERGENCY"
