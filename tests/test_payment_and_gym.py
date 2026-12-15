"""Pruebas unitarias y de integración del motor de tarifas, afiliados y antifraude."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import ParkingTicket
from app.services.payment_service import calculate_fee_breakdown


@pytest.fixture
def db_session() -> Generator[Session]:
    """Base de datos SQLite en memoria compartida para cada prueba."""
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
    """Cliente HTTP de pruebas conectado a la BD en memoria."""

    def override_get_db() -> Generator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_calculate_fee_breakdown_hour_or_fraction_rules() -> None:
    """Prueba unitaria pura de la matemática de 'hora o fracción' (sin BD ni HTTP)."""
    base = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)

    # 1. Visitante regular: 15 minutos -> mínimo 1 hora = 2000 COP
    v_15m = calculate_fee_breakdown(base, base + timedelta(minutes=15), 2000, 2, False)
    assert v_15m.billed_hours == 1
    assert v_15m.amount_cop == 2000

    # 2. Visitante regular: 1h 10m -> redondea a 2 horas = 4000 COP
    v_70m = calculate_fee_breakdown(base, base + timedelta(minutes=70), 2000, 2, False)
    assert v_70m.billed_hours == 2
    assert v_70m.amount_cop == 4000

    # 3. Miembro Gym: 1h 50m -> 2h facturadas, 2h gratis = 0 COP
    g_110m = calculate_fee_breakdown(base, base + timedelta(minutes=110), 2000, 2, True)
    assert g_110m.billed_hours == 2
    assert g_110m.free_hours_applied == 2
    assert g_110m.amount_cop == 0

    # 4. Miembro Gym: 2h 10m -> 3h facturadas, 2h gratis, 1h cobrable = 2000 COP
    g_130m = calculate_fee_breakdown(base, base + timedelta(minutes=130), 2000, 2, True)
    assert g_130m.billed_hours == 3
    assert g_130m.chargeable_hours == 1
    assert g_130m.amount_cop == 2000


def test_register_gym_member_autogenerates_short_hex_code(client: TestClient) -> None:
    """Si no se envía código al crear afiliado, se genera uno tipo GYM-XXXX."""
    response = client.post("/api/v1/gym-members", json={"full_name": "Jaime Janer"})

    assert response.status_code == 201
    data = response.json()
    assert data["member_code"].startswith("GYM-")
    assert len(data["member_code"]) == 8
    assert data["is_active"] is True


def test_gym_member_under_2h_validates_for_zero_cop(
    client: TestClient,
    db_session: Session,
) -> None:
    """Un miembro activo con menos de 2h valida recibo en $0 y pasa a VALIDATED."""
    client.post(
        "/api/v1/gym-members",
        json={"full_name": "Ana Gómez", "member_code": "GYM-001"},
    )
    client.post("/api/v1/parking/entry", json={"plate": "ABC123"})

    # Simulamos que entró hace 1 hora y 40 minutos
    ticket = db_session.scalar(
        select(ParkingTicket).where(ParkingTicket.plate == "ABC123")
    )
    assert ticket is not None
    ticket.entry_time = datetime.now(UTC) - timedelta(minutes=100)
    db_session.commit()

    response = client.post(
        "/api/v1/parking/validate",
        json={"plate": "abc-123", "gym_member_code": "gym-001"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "VALIDATED"
    assert data["amount_paid_cop"] == 0
    assert data["is_gym_member"] is True

    # Sigue ocupando 1 cupo hasta que cruce la barrera de salida (Bloque 5)
    status_resp = client.get("/api/v1/parking/status")
    assert status_resp.json()["occupied_spaces"] == 1


def test_gym_member_over_2h_pays_only_excess_hour(
    client: TestClient,
    db_session: Session,
) -> None:
    """Si un miembro del Gym lleva 2h 15m, descuenta 2h y paga solo 1h (2000 COP)."""
    client.post(
        "/api/v1/gym-members",
        json={"full_name": "Carlos Ruiz", "member_code": "GYM-002"},
    )
    client.post("/api/v1/parking/entry", json={"plate": "MTX45G"})

    ticket = db_session.scalar(
        select(ParkingTicket).where(ParkingTicket.plate == "MTX45G")
    )
    assert ticket is not None
    ticket.entry_time = datetime.now(UTC) - timedelta(minutes=135)
    db_session.commit()

    response = client.post(
        "/api/v1/parking/validate",
        json={"plate": "MTX45G", "gym_member_code": "GYM-002"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["billed_hours"] == 3
    assert data["free_hours_applied"] == 2
    assert data["chargeable_hours"] == 1
    assert data["amount_paid_cop"] == 2000


def test_inactive_gym_member_receives_clear_expiration_notice(
    client: TestClient,
) -> None:
    """Si el afiliado tiene la mensualidad vencida, responde HTTP 403 con aviso."""
    client.post(
        "/api/v1/gym-members",
        json={"full_name": "Laura Mora", "member_code": "GYM-999"},
    )
    client.patch("/api/v1/gym-members/GYM-999/status", json={"is_active": False})
    client.post("/api/v1/parking/entry", json={"plate": "ABC123"})

    response = client.post(
        "/api/v1/parking/validate",
        json={"plate": "ABC123", "gym_member_code": "GYM-999"},
    )

    assert response.status_code == 403
    assert "no tiene activa su mensualidad" in response.json()["detail"]


def test_antifraud_locks_gym_code_after_3_failed_attempts(client: TestClient) -> None:
    """Al fallar 3 códigos seguidos, bloquea códigos (429) pero deja pagar normal."""
    client.post(
        "/api/v1/gym-members",
        json={"full_name": "Socio Real", "member_code": "GYM-777"},
    )
    client.post("/api/v1/parking/entry", json={"plate": "ABC123"})

    # 3 intentos adivinando códigos falsos
    for expected_remaining in ("2", "1"):
        res = client.post(
            "/api/v1/parking/validate",
            json={"plate": "ABC123", "gym_member_code": "GYM-FAKE"},
        )
        assert res.status_code == 400
        assert f"Intentos restantes: {expected_remaining}" in res.json()["detail"]

    third = client.post(
        "/api/v1/parking/validate",
        json={"plate": "ABC123", "gym_member_code": "GYM-FAKE"},
    )
    assert third.status_code == 400
    assert "agotado los 3 intentos" in third.json()["detail"]

    # 4to intento: incluso si ahora adivina un código REAL (GYM-777), está bloqueado
    fourth = client.post(
        "/api/v1/parking/validate",
        json={"plate": "ABC123", "gym_member_code": "GYM-777"},
    )
    assert fourth.status_code == 429

    # Pero sí puede pagar su tarifa normal como visitante sin código para poder salir
    normal_pay = client.post("/api/v1/parking/validate", json={"plate": "ABC123"})
    assert normal_pay.status_code == 200
    assert normal_pay.json()["amount_paid_cop"] == 2000
    assert normal_pay.json()["status"] == "VALIDATED"


def test_custom_business_hourly_rate_updates_billing(client: TestClient) -> None:
    """Cambiar la tarifa comercial (ej. a 3500 COP) aplica al instante en el kiosco."""
    cfg = client.put(
        "/api/v1/parking/config",
        json={
            "business_name": "Centro Comercial Norte",
            "total_spaces": 300,
            "hourly_rate_cop": 3500,
            "gym_free_hours": 2,
            "exit_grace_minutes": 20,
        },
    )
    assert cfg.status_code == 200

    client.post("/api/v1/parking/entry", json={"plate": "ABC123"})
    pay = client.post("/api/v1/parking/validate", json={"plate": "ABC123"})

    assert pay.status_code == 200
    assert pay.json()["amount_paid_cop"] == 3500
