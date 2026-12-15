"""Lógica de negocio para registro y consulta de afiliados del gimnasio."""

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gym_member import GymMember
from app.schemas.gym_member import GymMemberCreateRequest


class DuplicateGymMemberCodeError(Exception):
    """Se lanza cuando se intenta registrar un código de miembro que ya existe."""


class GymMemberNotFoundError(Exception):
    """Se lanza cuando no se encuentra un afiliado con el código solicitado."""


def _generate_unique_member_code(db: Session) -> str:
    """Genera un código corto hexadecimal fácil de digitar en kiosco (ej. GYM-4F9A)."""
    while True:
        candidate = f"GYM-{secrets.token_hex(2).upper()}"
        exists = db.scalar(
            select(GymMember).where(GymMember.member_code == candidate)
        )
        if exists is None:
            return candidate


def create_gym_member(db: Session, payload: GymMemberCreateRequest) -> GymMember:
    """Crea un nuevo afiliado validando unicidad o autogenerando su código."""
    if payload.member_code is not None:
        existing = db.scalar(
            select(GymMember).where(GymMember.member_code == payload.member_code)
        )
        if existing is not None:
            raise DuplicateGymMemberCodeError(
                f"Ya existe un afiliado con el código {payload.member_code}."
            )
        code = payload.member_code
    else:
        code = _generate_unique_member_code(db)

    member = GymMember(
        member_code=code,
        full_name=payload.full_name.strip(),
        is_active=payload.is_active,
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


def list_gym_members(db: Session) -> list[GymMember]:
    """Lista todos los afiliados registrados ordenados por fecha de creación."""
    return list(db.scalars(select(GymMember).order_by(GymMember.id.asc())).all())


def update_gym_member_status(
    db: Session,
    member_code: str,
    is_active: bool,
) -> GymMember:
    """Activa o desactiva la mensualidad de un afiliado existente."""
    normalized_code = member_code.strip().upper()
    member = db.scalar(
        select(GymMember).where(GymMember.member_code == normalized_code)
    )
    if member is None:
        raise GymMemberNotFoundError(
            f"No existe ningún afiliado con el código {normalized_code}."
        )

    member.is_active = is_active
    db.commit()
    db.refresh(member)
    return member
