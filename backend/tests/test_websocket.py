import os
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_industrial_safety_ws.db"
from fastapi.testclient import TestClient
from app.main import app


def test_authenticated_websocket_initial_state():
    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"username": "operator", "password": "operator123"})
        token = login.json()["data"]["access_token"]
        with client.websocket_connect(f"/ws/plant/PLANT-001?token={token}") as websocket:
            event = websocket.receive_json()
            assert event["event_type"] == "initial_state"
            assert event["plant_id"] == "PLANT-001"
