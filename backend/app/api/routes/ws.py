from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.simulation.engine import engine


router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/plant/{plant_id}")
async def plant_socket(
    websocket: WebSocket,
    plant_id: str,
):
    await websocket.accept()
    engine.clients.add(websocket)

    await websocket.send_json(
        {
            "event_type": "initial_state",
            "plant_id": plant_id,
            "payload": engine.state.snapshot(),
        }
    )

    try:
        while True:
            message = await websocket.receive_text()

            if message == "ping":
                await websocket.send_json(
                    {
                        "event_type": "heartbeat",
                        "plant_id": plant_id,
                        "payload": {
                            "status": "connected",
                        },
                    }
                )

    except WebSocketDisconnect:
        engine.clients.discard(websocket)

    except Exception:
        engine.clients.discard(websocket)

        try:
            await websocket.close()
        except Exception:
            pass