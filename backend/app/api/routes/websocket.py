import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.simulation.engine import engine
from app.websocket.events import EventEnvelope
from app.websocket.manager import manager


router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/plant/{plant_id}")
async def plant_socket(
    websocket: WebSocket,
    plant_id: str,
):
    await manager.connect(
        plant_id,
        websocket,
    )

    await websocket.send_json(
        EventEnvelope(
            event_type="initial_state",
            plant_id=plant_id,
            payload={
                "message": "Connected",
                "subscription": "all",
                "state": engine.state.snapshot(),
            },
        ).model_dump(mode="json")
    )

    try:
        while True:
            try:
                message = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=20,
                )

                if message == "ping":
                    await websocket.send_json(
                        EventEnvelope(
                            event_type="heartbeat",
                            plant_id=plant_id,
                        ).model_dump(mode="json")
                    )

            except asyncio.TimeoutError:
                await websocket.send_json(
                    EventEnvelope(
                        event_type="heartbeat",
                        plant_id=plant_id,
                    ).model_dump(mode="json")
                )

    except WebSocketDisconnect:
        await manager.disconnect(
            plant_id,
            websocket,
        )

    except Exception:
        await manager.disconnect(
            plant_id,
            websocket,
        )

        try:
            await websocket.close()
        except Exception:
            pass