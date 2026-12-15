"""Endpoints HTTP para disponibilidad, configuración, entrada, kiosco y salida."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.parking_config import ParkingConfig
from app.schemas.parking import (
    ParkingConfigResponse,
    ParkingConfigUpdateRequest,
    ParkingStatusResponse,
    TicketEntryResponse,
    TicketExitResponse,
    VehicleEntryRequest,
    VehicleExitRequest,
)
from app.schemas.payment import TicketValidationRequest, TicketValidationResponse
from app.services.parking_service import (
    ExitGracePeriodExpiredError,
    ParkingFullError,
    TicketNotValidatedError,
    VehicleAlreadyInsideError,
    VehicleNotInsideError,
    get_parking_status,
    process_vehicle_exit,
    register_vehicle_entry,
    update_parking_config,
)
from app.services.payment_service import (
    ActiveTicketNotFoundError,
    GymAttemptsExceededError,
    InactiveGymMembershipError,
    InvalidGymCodeError,
    TicketAlreadyValidatedError,
    validate_and_pay_ticket,
)

router = APIRouter(prefix="/api/v1/parking", tags=["Parqueadero - Operación y Kiosco"])

# Alias de tipo moderno en FastAPI para inyectar la sesión de BD por petición.
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/status", response_model=ParkingStatusResponse)
def read_parking_status(db: DbSession) -> ParkingStatusResponse:
    """Devuelve cupos totales, ocupados, disponibles y tarifa actual (display LED)."""
    return get_parking_status(db)


@router.put("/config", response_model=ParkingConfigResponse)
def modify_parking_config(
    payload: ParkingConfigUpdateRequest,
    db: DbSession,
) -> ParkingConfig:
    """Actualiza la tarifa por hora, total de cupos y horas gratis del negocio."""
    return update_parking_config(db, payload)


@router.post(
    "/entry",
    response_model=TicketEntryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_vehicle_entry(
    payload: VehicleEntryRequest,
    db: DbSession,
) -> TicketEntryResponse:
    """Registra el ingreso de un vehículo, emite ticket y descuenta un cupo."""
    try:
        ticket = register_vehicle_entry(db, payload.plate)
    except VehicleAlreadyInsideError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ParkingFullError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    current_status = get_parking_status(db)
    return TicketEntryResponse(
        id=ticket.id,
        plate=ticket.plate,
        status=ticket.status,
        entry_time=ticket.entry_time,
        available_spaces=current_status.available_spaces,
    )


@router.post("/validate", response_model=TicketValidationResponse)
def validate_ticket_at_kiosk(
    payload: TicketValidationRequest,
    db: DbSession,
) -> TicketValidationResponse:
    """Liquida y valida el recibo en el kiosco (incluso cuando el total es 0)."""
    try:
        return validate_and_pay_ticket(
            db=db,
            raw_plate=payload.plate,
            gym_member_code=payload.gym_member_code,
        )
    except ActiveTicketNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TicketAlreadyValidatedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except InvalidGymCodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except InactiveGymMembershipError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except GymAttemptsExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc


@router.post("/exit", response_model=TicketExitResponse)
def register_vehicle_exit(
    payload: VehicleExitRequest,
    db: DbSession,
) -> TicketExitResponse:
    """Verifica el estado validado y ventana de gracia; abre barrera y libera cupo."""
    try:
        return process_vehicle_exit(db, payload.plate)
    except VehicleNotInsideError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except (TicketNotValidatedError, ExitGracePeriodExpiredError) as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
