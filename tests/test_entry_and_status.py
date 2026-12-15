"""Pruebas de integración para el display de cupos y registro de entrada vehicular."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import ParkingConfig, ParkingTicket, TicketStatus


@pytest.fixture
def db_session() -> Generator[Session]:
    """Base de datos SQLite en memoria compartida entre el test y TestClient."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient]:
    """Cliente HTTP de pruebas inyectando la sesión de BD en memoria."""

    def override_get_db() -> Generator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_parking_status_starts_with_200_available_spaces(client: TestClient) -> None:
    """El display LED inicial debe mostrar 200 cupos disponibles y 0 ocupados."""
    response = client.get("/api/v1/parking/status")

    assert response.status_code == 200
    data = response.json()
    assert data["total_spaces"] == 200
    assert data["occupied_spaces"] == 0
    assert data["available_spaces"] == 200
    assert data["hourly_rate_cop"] == 2000
    assert data["is_full"] is False


def test_vehicle_entry_normalizes_plate_and_decrements_space(
    client: TestClient,
) -> None:
    """Debe limpiar espacios/guiones, pasar a mayúsculas y restar 1 cupo disponible."""
    response = client.post("/api/v1/parking/entry", json={"plate": " abc-123 "})

    assert response.status_code == 201
    data = response.json()
    assert data["plate"] == "ABC123"
    assert data["status"] == "ACTIVE"
    assert data["available_spaces"] == 199


def test_motorcycle_plate_format_is_accepted(client: TestClient) -> None:
    """Las placas colombianas de motocicleta (AAA12A) deben ser aceptadas."""
    response = client.post("/api/v1/parking/entry", json={"plate": "mtx-45g"})

    assert response.status_code == 201
    assert response.json()["plate"] == "MTX45G"


def test_invalid_plate_format_returns_422(client: TestClient) -> None:
    """Un texto que no cumpla el formato de placa debe ser rechazado con HTTP 422."""
    response = client.post("/api/v1/parking/entry", json={"plate": "HOLA99"})

    assert response.status_code == 422


def test_duplicate_active_vehicle_cannot_enter_twice(client: TestClient) -> None:
    """No se permite registrar entrada si la misma placa ya sigue adentro."""
    first = client.post("/api/v1/parking/entry", json={"plate": "ABC123"})
    assert first.status_code == 201

    second = client.post("/api/v1/parking/entry", json={"plate": "abc-123"})
    assert second.status_code == 409
    assert "ya se encuentra dentro" in second.json()["detail"]


def test_exited_vehicle_can_enter_again_next_visit(
    client: TestClient,
    db_session: Session,
) -> None:
    """Un cliente que ya salió ayer (EXITED) sí puede volver a ingresar hoy."""
    past_ticket = ParkingTicket(plate="ABC123", status=TicketStatus.EXITED)
    db_session.add(past_ticket)
    db_session.commit()

    response = client.post("/api/v1/parking/entry", json={"plate": "ABC123"})
    assert response.status_code == 201
    assert response.json()["status"] == "ACTIVE"


def test_entry_rejected_when_parking_is_full(
    client: TestClient,
    db_session: Session,
) -> None:
    """Si los cupos llegan a 0, debe rechazar nuevos ingresos e indicar lleno."""
    small_lot = ParkingConfig(total_spaces=1)
    db_session.add(small_lot)
    db_session.commit()

    first = client.post("/api/v1/parking/entry", json={"plate": "ABC123"})
    assert first.status_code == 201
    assert first.json()["available_spaces"] == 0

    second = client.post("/api/v1/parking/entry", json={"plate": "XYZ789"})
    assert second.status_code == 409
    assert "lleno" in second.json()["detail"]

    status_resp = client.get("/api/v1/parking/status")
    assert status_resp.json()["is_full"] is True
