"""Pruebas unitarias de los modelos de base de datos usando SQLite en memoria."""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base
from app.models import GymMember, ParkingConfig, ParkingTicket, TicketStatus


@pytest.fixture
def db_session() -> Generator[Session]:
    """Crea una base de datos limpia en memoria RAM para cada prueba individual."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()


def test_parking_config_uses_defaults_and_allows_custom_rate(
    db_session: Session,
) -> None:
    """La configuración debe arrancar en 2000 COP/h y permitir actualizarse."""
    config = ParkingConfig()
    db_session.add(config)
    db_session.commit()
    db_session.refresh(config)

    assert config.total_spaces == 200
    assert config.hourly_rate_cop == 2000
    assert config.gym_free_hours == 2

    # Simulamos vender el software a otro negocio con tarifa de 3500 COP/h
    config.hourly_rate_cop = 3500
    db_session.commit()
    assert config.hourly_rate_cop == 3500


def test_gym_member_code_must_be_unique(db_session: Session) -> None:
    """No pueden existir dos afiliados del gimnasio con el mismo código único."""
    member_one = GymMember(member_code="GYM-001", full_name="Ana Gómez")
    member_two = GymMember(member_code="GYM-001", full_name="Carlos Ruiz")

    db_session.add(member_one)
    db_session.commit()

    db_session.add(member_two)
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_parking_ticket_starts_active_and_unpaid(db_session: Session) -> None:
    """Un ticket recién creado debe iniciar en estado ACTIVE y monto pagado 0."""
    ticket = ParkingTicket(plate="ABC123")
    db_session.add(ticket)
    db_session.commit()
    db_session.refresh(ticket)

    assert ticket.id is not None
    assert ticket.plate == "ABC123"
    assert ticket.status == TicketStatus.ACTIVE
    assert ticket.amount_paid_cop == 0
    assert ticket.is_gym_member is False
    assert ticket.validated_at is None
    assert ticket.exit_time is None
