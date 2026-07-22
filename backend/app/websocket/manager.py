import asyncio
from collections import defaultdict
from fastapi import WebSocket
from app.websocket.events import EventEnvelope


class ConnectionManager:
    def __init__(self) -> None:
        self.connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, plant_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.connections[plant_id].add(websocket)

    async def disconnect(self, plant_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            self.connections[plant_id].discard(websocket)

    async def broadcast(self, plant_id: str, event: EventEnvelope) -> None:
        dead: list[WebSocket] = []
        for websocket in list(self.connections.get(plant_id, set())):
            try:
                await websocket.send_json(event.model_dump(mode="json"))
            except Exception:
                dead.append(websocket)
        for websocket in dead:
            await self.disconnect(plant_id, websocket)


manager = ConnectionManager()
