"""Modelo de parámetros configurables del negocio (tarifas y cupos)."""

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import (
    DEFAULT_BUSINESS_NAME,
    DEFAULT_EXIT_GRACE_MINUTES,
    DEFAULT_GYM_FREE_HOURS,
    DEFAULT_HOURLY_RATE_COP,
    DEFAULT_TOTAL_SPACES,
)
from app.core.database import Base


class ParkingConfig(Base):
    """Almacena las reglas comerciales editables por cada parqueadero/negocio."""

    __tablename__ = "parking_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_name: Mapped[str] = mapped_column(
        String(120), default=DEFAULT_BUSINESS_NAME, nullable=False
    )
    total_spaces: Mapped[int] = mapped_column(
        Integer, default=DEFAULT_TOTAL_SPACES, nullable=False
    )
    # Usamos Integer para dinero en COP (evita errores de precisión de float).
    hourly_rate_cop: Mapped[int] = mapped_column(
        Integer, default=DEFAULT_HOURLY_RATE_COP, nullable=False
    )
    gym_free_hours: Mapped[int] = mapped_column(
        Integer, default=DEFAULT_GYM_FREE_HOURS, nullable=False
    )
    exit_grace_minutes: Mapped[int] = mapped_column(
        Integer, default=DEFAULT_EXIT_GRACE_MINUTES, nullable=False
    )
