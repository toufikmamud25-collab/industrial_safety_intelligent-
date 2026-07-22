import os
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_industrial_safety.db"
from fastapi.testclient import TestClient
from app.main import app


def test_health_and_login():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        login = client.post("/api/auth/login", json={"username": "operator", "password": "operator123"})
        assert login.status_code == 200
        token = login.json()["data"]["access_token"]
        plants = client.get("/api/plants", headers={"Authorization": f"Bearer {token}"})
        assert plants.status_code == 200
        assert plants.json()["data"][0]["id"] == "PLANT-001"
