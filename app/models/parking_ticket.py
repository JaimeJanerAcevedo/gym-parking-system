"""Modelo de ticket/sesión de parqueo y su máquina de estados."""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utc_now() -> datetime:
    """Retorna la fecha y hora actual en UTC."""
    return datetime.now(UTC)


class TicketStatus(StrEnum):
    """Estados posibles de un vehículo dentro del flujo del parqueadero."""

    ACTIVE = "ACTIVE"  # Adentro, ocupando cupo, pendiente de validar en kiosco
    VALIDATED = "VALIDATED"  # Ya pagó o validó en $0 en kiosco; autorizado para salir
    EXITED = "EXITED"  # Ya cruzó la barrera de salida; cupo liberado


class ParkingTicket(Base):
    """Representa el recibo y el ciclo de vida de un vehículo en el parqueadero."""

    __tablename__ = "parking_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plate: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus), default=TicketStatus.ACTIVE, index=True, nullable=False
    )

    entry_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )
    validated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    exit_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    is_gym_member: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gym_member_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    failed_gym_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    amount_paid_cop: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
