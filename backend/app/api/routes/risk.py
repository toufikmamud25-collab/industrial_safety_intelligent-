from fastapi import APIRouter, HTTPException

from app.agents.coordinator import coordinator
from app.schemas.common import ApiResponse
from app.simulation.engine import engine
from app.risk.compound_engine import (
    compound_risk_engine,
)

router = APIRouter(
    prefix="/api/risk",
    tags=["Risk"],
)


@router.post("/evaluate")
async def evaluate():
    result = coordinator.evaluate(engine.state)

    assessment = result["fusion"]
    assessment["agents"] = result["agent_decisions"]

    return ApiResponse(data=assessment)


@router.get("/live")
async def live():
    if engine.state.agent_decisions:
        latest = engine.state.agent_decisions[-1]
    else:
        result = coordinator.evaluate(engine.state)
        latest = result["fusion"]
        latest["agents"] = result.get("agent_decisions", [])

    return ApiResponse(data=latest)


@router.get("/zones")
async def zones():
    return ApiResponse(
        data=[
            zone.__dict__
            for zone in engine.state.zones.values()
        ]
    )


@router.get("/history")
async def history(limit: int = 100):
    safe_limit = max(
        1,
        min(limit, 500),
    )

    return ApiResponse(
        data=engine.state.agent_decisions[-safe_limit:],
    )


@router.get("/explanation/{assessment_id}")
async def explanation(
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

    return ApiResponse(
        data={
            "assessment_id": assessment_id,
            "calculation": item.get("calculation"),
            "rules_triggered": item.get("rules_triggered", []),
            "reasons": item.get("reasons", []),
            "agents": item.get("agents", []),
            "recommended_actions": item.get(
                "recommended_actions",
                [],
            ),
            "confidence": item.get("confidence", 0),
        }
    )
@router.post("/compound/evaluate")
async def evaluate_compound_risk():
    assessment = compound_risk_engine.evaluate(
        engine.state.snapshot()
    )

    return ApiResponse(data=assessment)


@router.get("/compound/live")
async def live_compound_risk():
    assessment = compound_risk_engine.evaluate(
        engine.state.snapshot()
    )

    return ApiResponse(data=assessment)