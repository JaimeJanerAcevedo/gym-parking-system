"""Esquemas Pydantic para liquidación y validación de recibos en el kiosco."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.parking_ticket import TicketStatus
from app.schemas.parking import normalize_and_validate_plate


class TicketValidationRequest(BaseModel):
    """Datos enviados desde el kiosco de pago antes de dirigirse a la salida."""

    plate: str = Field(..., examples=["ABC-123"])
    gym_member_code: str | None = Field(
        default=None,
        max_length=32,
        examples=["GYM-001"],
        description="Código opcional de afiliado al gimnasio para aplicar 2h gratis.",
    )

    @field_validator("plate")
    @classmethod
    def validate_plate(cls, value: str) -> str:
        """Normaliza y verifica el formato de la placa."""
        return normalize_and_validate_plate(value)

    @field_validator("gym_member_code")
    @classmethod
    def normalize_gym_code(cls, value: str | None) -> str | None:
        """Limpia espacios en blanco del código de gimnasio si fue suministrado."""
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None


class TicketValidationResponse(BaseModel):
    """Recibo detallado tras validar o pagar el parqueadero en el kiosco."""

    ticket_id: int
    plate: str
    status: TicketStatus
    entry_time: datetime
    validated_at: datetime
    elapsed_minutes: int
    billed_hours: int
    free_hours_applied: int
    chargeable_hours: int
    amount_paid_cop: int
    total_ticket_paid_cop: int
    is_gym_member: bool
    gym_member_code: str | None
    message: str
