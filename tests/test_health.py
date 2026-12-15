"""Pruebas de humo (smoke tests) para verificar el arranque de la API."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check_returns_ok() -> None:
    """El endpoint /health debe responder HTTP 200 y estado 'ok'."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "gym-parking-system",
    }
