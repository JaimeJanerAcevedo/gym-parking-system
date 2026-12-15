"""Esquemas Pydantic para registro y gestión de afiliados al gimnasio."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GymMemberCreateRequest(BaseModel):
    """Datos para registrar un afiliado (el código se autogenera si se omite)."""

    full_name: str = Field(..., min_length=2, max_length=120, examples=["Ana Gómez"])
    member_code: str | None = Field(
        default=None,
        min_length=3,
        max_length=32,
        examples=["GYM-001"],
        description="Código opcional; si no se envía, se genera uno tipo GYM-A1B2.",
    )
    is_active: bool = Field(default=True)

    @field_validator("member_code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        """Limpia espacios y estandariza el código en mayúsculas."""
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None


class GymMemberStatusUpdateRequest(BaseModel):
    """Permite activar o suspender la mensualidad de un afiliado del gimnasio."""

    is_active: bool


class GymMemberResponse(BaseModel):
    """Representación pública de un afiliado del gimnasio."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    member_code: str
    full_name: str
    is_active: bool
    created_at: datetime
