"""Esquemas Pydantic para validación de placas, entrada de vehículos y aforo."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.parking_ticket import TicketStatus

# Formatos estándar en Colombia (RUNT):
# - Carro particular/público: 3 letras + 3 números (ej. ABC123)
# - Motocicleta: 3 letras + 2 números + 1 letra (ej. MTX45G)
COLOMBIAN_PLATE_REGEX = re.compile(r"^[A-Z]{3}(?:\d{3}|\d{2}[A-Z])$")


def normalize_and_validate_plate(raw_plate: str) -> str:
    """Limpia espacios/guiones, pasa a mayúsculas y valida formato de placa."""
    cleaned = raw_plate.strip().upper().replace("-", "").replace(" ", "")
    if not COLOMBIAN_PLATE_REGEX.match(cleaned):
        raise ValueError(
            "Formato de placa inválido. Use formato carro (ABC123) o moto (ABC12D)."
        )
    return cleaned


class VehicleEntryRequest(BaseModel):
    """Datos requeridos cuando un vehículo llega a la barrera de entrada."""

    plate: str = Field(
        ...,
        min_length=5,
        max_length=12,
        examples=["ABC-123", "MTX45G"],
        description="Placa del vehículo (se normaliza automáticamente a mayúsculas).",
    )

    @field_validator("plate")
    @classmethod
    def validate_plate_format(cls, value: str) -> str:
        """Normaliza y valida la placa antes de llegar a la capa de negocio."""
        return normalize_and_validate_plate(value)


class TicketEntryResponse(BaseModel):
    """Recibo emitido al registrar exitosamente el ingreso de un vehículo."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    plate: str
    status: TicketStatus
    entry_time: datetime
    available_spaces: int


class ParkingStatusResponse(BaseModel):
    """Estado en tiempo real del parqueadero (alimenta el tablero/display LED)."""

    business_name: str
    total_spaces: int
    occupied_spaces: int
    available_spaces: int
    hourly_rate_cop: int
    gym_free_hours: int
    is_full: bool
