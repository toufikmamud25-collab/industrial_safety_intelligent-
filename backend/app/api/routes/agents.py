from fastapi import APIRouter, HTTPException

from app.agents.coordinator import coordinator
from app.schemas.common import ApiResponse
from app.simulation.engine import engine


router = APIRouter(
    prefix="/api/agents",
    tags=["Agents"],
)


@router.get("/status")
async def status():
    agents = []

    for agent in coordinator.individual:
        agents.append(
            {
                "id": agent.agent_id,
                "name": agent.agent_name,
                "enabled": engine.state.enabled_agents.get(
                    agent.agent_id,
                    True,
                ),
                "status": "HEALTHY",
                "last_tick": engine.state.tick,
            }
        )

    agents.extend(
        [
            {
                "id": "risk_fusion",
                "name": "Risk Fusion Agent",
                "enabled": engine.state.enabled_agents.get(
                    "risk_fusion",
                    True,
                ),
                "status": "HEALTHY",
                "last_tick": engine.state.tick,
            },
            {
                "id": "emergency",
                "name": "Emergency Response Orchestrator",
                "enabled": engine.state.enabled_agents.get(
                    "emergency",
                    True,
                ),
                "status": "HEALTHY",
                "last_tick": engine.state.tick,
            },
        ]
    )

    return ApiResponse(data=agents)


@router.get("/decisions")
async def decisions(limit: int = 20):
    safe_limit = max(
        1,
        min(limit, 100),
    )

    return ApiResponse(
        data=engine.state.agent_decisions[-safe_limit:],
    )


@router.get("/decisions/{assessment_id}")
async def decision(
    assessment_id: str,
):
    item = next(
        (
            decision
            for decision in engine.state.agent_decisions
            if decision.get("assessment_id") == assessment_id
        ),
        None,
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Assessment not found",
        )

    return ApiResponse(data=item)


@router.post("/{agent_id}/enabled/{enabled}")
async def set_enabled(
    agent_id: str,
    enabled: bool,
):
    if agent_id not in engine.state.enabled_agents:
        raise HTTPException(
            status_code=404,
            detail="Agent not found",
        )

    engine.state.enabled_agents[agent_id] = enabled

    return ApiResponse(
        data={
            "agent_id": agent_id,
            "enabled": enabled,
        }
    )