"""Endpoints HTTP para consulta de disponibilidad (display LED) e ingreso vehicular."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.parking import (
    ParkingStatusResponse,
    TicketEntryResponse,
    VehicleEntryRequest,
)
from app.services.parking_service import (
    ParkingFullError,
    VehicleAlreadyInsideError,
    get_parking_status,
    register_vehicle_entry,
)

router = APIRouter(prefix="/api/v1/parking", tags=["Parqueadero - Entrada y Cupos"])

# Alias de tipo moderno en FastAPI para inyectar la sesión de BD por petición.
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/status", response_model=ParkingStatusResponse)
def read_parking_status(db: DbSession) -> ParkingStatusResponse:
    """Devuelve cupos totales, ocupados, disponibles y tarifa actual (display LED)."""
    return get_parking_status(db)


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
