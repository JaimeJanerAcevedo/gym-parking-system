"""Endpoints HTTP para administración de afiliados al gimnasio."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.gym_member import GymMember
from app.schemas.gym_member import (
    GymMemberCreateRequest,
    GymMemberResponse,
    GymMemberStatusUpdateRequest,
)
from app.services.gym_service import (
    DuplicateGymMemberCodeError,
    GymMemberNotFoundError,
    create_gym_member,
    list_gym_members,
    update_gym_member_status,
)

router = APIRouter(prefix="/api/v1/gym-members", tags=["Gimnasio - Afiliados"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post(
    "",
    response_model=GymMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_member(
    payload: GymMemberCreateRequest,
    db: DbSession,
) -> GymMember:
    """Registra un afiliado (con código propio o autogenerado tipo GYM-A1B2)."""
    try:
        return create_gym_member(db, payload)
    except DuplicateGymMemberCodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get("", response_model=list[GymMemberResponse])
def read_members(db: DbSession) -> list[GymMember]:
    """Lista todos los afiliados registrados del gimnasio."""
    return list_gym_members(db)


@router.patch("/{member_code}/status", response_model=GymMemberResponse)
def change_member_status(
    member_code: str,
    payload: GymMemberStatusUpdateRequest,
    db: DbSession,
) -> GymMember:
    """Activa o suspende la mensualidad de un afiliado por su código."""
    try:
        return update_gym_member_status(db, member_code, payload.is_active)
    except GymMemberNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
