from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.schemas.common import ApiResponse
from app.simulation.engine import engine
from app.simulation.scenarios import SCENARIOS


router = APIRouter(
    prefix="/api",
    tags=["Simulation"],
)


# =========================================================
# Request Models
# =========================================================


class SpeedRequest(BaseModel):
    speed: float = Field(
        ge=0.5,
        le=10,
    )


class ModeRequest(BaseModel):
    auto_response: bool | None = None
    human_approval_mode: bool | None = None


class InjectionRequest(BaseModel):
    kind: str = Field(
        min_length=1,
    )
    enabled: bool = True


class EmergencyAction(BaseModel):
    action: str = Field(
        min_length=1,
    )


# =========================================================
# Simulation State
# =========================================================


@router.get("/simulation/state")
async def state():
    return ApiResponse(
        data=engine.state.snapshot(),
    )


@router.get("/simulation/scenarios")
async def scenarios():
    return ApiResponse(
        data=list(SCENARIOS.keys()),
    )


@router.get("/simulation/health")
async def simulation_health():
    """
    Shows whether the background simulation task is alive.

    This endpoint is useful for debugging the issue where
    the scenario changes but ticks no longer increase.
    """

    return ApiResponse(
        data=engine.background_status(),
    )


# =========================================================
# Start / Pause / Reset
# =========================================================


@router.post("/simulation/start")
async def start():
    try:
        await engine.ensure_background_running()

        engine.state.running = True

        return ApiResponse(
            data={
                "running": True,
                "scenario": engine.state.scenario,
                "tick": engine.state.tick,
                "stage": engine.state.stage,
            }
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to start simulation: "
                f"{type(exc).__name__}: {exc}"
            ),
        ) from exc


@router.post("/simulation/pause")
async def pause():
    engine.state.running = False

    return ApiResponse(
        data={
            "running": False,
            "scenario": engine.state.scenario,
            "tick": engine.state.tick,
            "stage": engine.state.stage,
        }
    )


@router.post("/simulation/reset")
async def reset():
    try:
        result = await engine.reset()

        # Ensure that reset did not leave the engine
        # without a running background task.
        await engine.ensure_background_running()

        return ApiResponse(
            data=result,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to reset simulation: "
                f"{type(exc).__name__}: {exc}"
            ),
        ) from exc


# =========================================================
# Scenario Control
# =========================================================


@router.post(
    "/simulation/scenario/{scenario_name}"
)
async def scenario(
    scenario_name: str,
):
    if scenario_name not in SCENARIOS:
        raise HTTPException(
            status_code=404,
            detail={
                "message": (
                    f"Unknown scenario: {scenario_name}"
                ),
                "available_scenarios": list(
                    SCENARIOS.keys()
                ),
            },
        )

    try:
        # Restart the background loop if a previous
        # simulation step caused it to fail.
        await engine.ensure_background_running()

        result = await engine.configure(
            scenario_name,
        )

        # Configure should set this, but setting it here
        # makes the endpoint safe even if configure changes.
        engine.state.running = True

        return ApiResponse(
            data=result,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to start scenario: "
                f"{type(exc).__name__}: {exc}"
            ),
        ) from exc


# =========================================================
# Simulation Speed and Manual Step
# =========================================================


@router.post("/simulation/speed")
async def speed(
    body: SpeedRequest,
):
    engine.state.speed = body.speed

    return ApiResponse(
        data={
            "speed": body.speed,
        }
    )


@router.post("/simulation/step")
async def step():
    try:
        result = await engine.step()

        return ApiResponse(
            data=result,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Simulation step failed: "
                f"{type(exc).__name__}: {exc}"
            ),
        ) from exc


# =========================================================
# Automation and Approval Mode
# =========================================================


@router.post("/simulation/mode")
async def mode(
    body: ModeRequest,
):
    if body.auto_response is not None:
        engine.state.auto_response = (
            body.auto_response
        )

    if body.human_approval_mode is not None:
        engine.state.human_approval_mode = (
            body.human_approval_mode
        )

    return ApiResponse(
        data={
            "auto_response": (
                engine.state.auto_response
            ),
            "human_approval_mode": (
                engine.state.human_approval_mode
            ),
        }
    )


# =========================================================
# Hazard Injection
# =========================================================


@router.post("/simulation/inject")
async def inject(
    body: InjectionRequest,
):
    try:
        await engine.ensure_background_running()

        engine.state.injections[
            body.kind
        ] = body.enabled

        return ApiResponse(
            data={
                "kind": body.kind,
                "enabled": body.enabled,
                "injections": (
                    engine.state.injections
                ),
            }
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to inject hazard: "
                f"{type(exc).__name__}: {exc}"
            ),
        ) from exc


# =========================================================
# Risk
# =========================================================


@router.get("/risk/live")
async def risk():
    return ApiResponse(
        data={
            "score": engine.state.plant_risk,
            "severity": engine.state.severity,
            "stage": engine.state.stage,
            "scenario": engine.state.scenario,
            "tick": engine.state.tick,
            "active_incident_id": (
                engine.state.active_incident_id
            ),
            "zones": [
                zone.__dict__
                for zone
                in engine.state.zones.values()
            ],
        }
    )


@router.get("/risk/history")
async def risk_history():
    return ApiResponse(
        data=engine.state.agent_decisions,
    )


# =========================================================
# Agents
# =========================================================


@router.get("/agents/decisions")
async def decisions():
    return ApiResponse(
        data=engine.state.agent_decisions,
    )


# =========================================================
# Workers and Evacuation
# =========================================================


@router.get(
    "/workers/evacuation-status"
)
async def evacuation():
    return ApiResponse(
        data=engine.state.emergency,
    )


# =========================================================
# Incidents
# =========================================================


@router.get("/simulation/incidents")
async def incidents():
    current_state = engine.state

    if not current_state.active_incident_id:
        return ApiResponse(
            data=[],
        )

    return ApiResponse(
        data=[
            {
                "id": (
                    current_state
                    .active_incident_id
                ),
                "status": (
                    current_state.emergency.get(
                        "status",
                        "ACTIVE",
                    )
                ),
                "severity": (
                    current_state.severity
                ),
                "scenario": (
                    current_state.scenario
                ),
                "stage": (
                    current_state.stage
                ),
                "tick": current_state.tick,
                "emergency": (
                    current_state.emergency
                ),
            }
        ]
    )


# =========================================================
# Emergency Actions
# =========================================================


@router.post(
    "/emergency/{incident_id}/action"
)
async def emergency(
    incident_id: str,
    body: EmergencyAction,
):
    if (
        incident_id
        != engine.state.active_incident_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    try:
        await engine.ensure_background_running()

        result = await engine.action(
            body.action,
        )

        return ApiResponse(
            data=result,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Emergency action failed: "
                f"{type(exc).__name__}: {exc}"
            ),
        ) from exc