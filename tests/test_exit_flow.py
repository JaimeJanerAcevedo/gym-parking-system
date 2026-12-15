"""Pruebas de integración de la barrera de salida y tiempo de gracia (15 min)."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import ParkingTicket, TicketStatus


@pytest.fixture
def db_session() -> Generator[Session]:
    """Base de datos SQLite en memoria aislada por prueba."""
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
    """Cliente HTTP de pruebas inyectando la BD en memoria."""

    def override_get_db() -> Generator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_exit_denied_if_vehicle_is_not_inside(client: TestClient) -> None:
    """Si una placa que nunca entró intenta salir, responde HTTP 404."""
    response = client.post("/api/v1/parking/exit", json={"plate": "ABC123"})

    assert response.status_code == 404


def test_exit_denied_if_ticket_was_not_validated_at_kiosk(client: TestClient) -> None:
    """Un vehículo que entró pero no pasó por el kiosco no puede abrir la barrera."""
    client.post("/api/v1/parking/entry", json={"plate": "ABC123"})

    response = client.post("/api/v1/parking/exit", json={"plate": "ABC123"})

    assert response.status_code == 403
    assert "debe validar su recibo" in response.json()["detail"]


def test_full_cycle_entry_validate_and_exit_frees_parking_space(
    client: TestClient,
) -> None:
    """Ciclo completo: entra (199 libres) -> valida $0 Gym -> sale (200 libres)."""
    client.post(
        "/api/v1/gym-members",
        json={"full_name": "Jaime Janer", "member_code": "GYM-100"},
    )

    entry = client.post("/api/v1/parking/entry", json={"plate": "abc-123"})
    assert entry.json()["available_spaces"] == 199

    val = client.post(
        "/api/v1/parking/validate",
        json={"plate": "ABC123", "gym_member_code": "GYM-100"},
    )
    assert val.status_code == 200
    assert val.json()["amount_paid_cop"] == 0

    exit_res = client.post("/api/v1/parking/exit", json={"plate": "ABC123"})
    assert exit_res.status_code == 200
    data = exit_res.json()
    assert data["barrier_opened"] is True
    assert data["status"] == "EXITED"
    assert data["available_spaces"] == 200


def test_grace_period_expired_requires_paying_only_surplus_not_double(
    client: TestClient,
    db_session: Session,
) -> None:
    """Si tarda >15 min en salir y cruza a otra hora, solo paga el excedente."""
    client.post("/api/v1/parking/entry", json={"plate": "ABC123"})

    # 1. Entró hace 50 min y paga su primera hora en el kiosco ($2000 COP)
    ticket = db_session.scalar(
        select(ParkingTicket).where(ParkingTicket.plate == "ABC123")
    )
    assert ticket is not None
    ticket.entry_time = datetime.now(UTC) - timedelta(minutes=50)
    db_session.commit()

    first_pay = client.post("/api/v1/parking/validate", json={"plate": "ABC123"})
    assert first_pay.status_code == 200
    assert first_pay.json()["amount_paid_cop"] == 2000

    # 2. Se queda tomando café 40 min después de pagar (lleva 90 min en total = 2h)
    ticket.entry_time = datetime.now(UTC) - timedelta(minutes=90)
    ticket.validated_at = datetime.now(UTC) - timedelta(minutes=40)
    db_session.commit()

    # 3. Al llegar a la barrera, le niega la salida y revierte el ticket a ACTIVE
    blocked_exit = client.post("/api/v1/parking/exit", json={"plate": "ABC123"})
    assert blocked_exit.status_code == 403
    assert "minutos de gracia" in blocked_exit.json()["detail"]

    db_session.refresh(ticket)
    assert ticket.status == TicketStatus.ACTIVE

    # 4. Vuelve al kiosco: 2 horas totales ($4000) menos $2000 ya pagados = $2000 extra
    second_pay = client.post("/api/v1/parking/validate", json={"plate": "ABC123"})
    assert second_pay.status_code == 200
    assert second_pay.json()["amount_paid_cop"] == 2000
    assert second_pay.json()["total_ticket_paid_cop"] == 4000

    # 5. Ahora sí llega a la barrera dentro de los 15 min y sale sin problema
    final_exit = client.post("/api/v1/parking/exit", json={"plate": "ABC123"})
    assert final_exit.status_code == 200
    assert final_exit.json()["barrier_opened"] is True
    assert final_exit.json()["total_paid_cop"] == 4000
