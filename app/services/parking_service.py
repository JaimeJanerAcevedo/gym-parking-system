"""Lógica de negocio para control de cupos, entrada y barrera de salida."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.parking_config import ParkingConfig
from app.models.parking_ticket import ParkingTicket, TicketStatus
from app.schemas.parking import (
    ParkingConfigUpdateRequest,
    ParkingStatusResponse,
    TicketExitResponse,
    normalize_and_validate_plate,
)


class ParkingFullError(Exception):
    """Se lanza cuando no quedan cupos disponibles en el parqueadero."""


class VehicleAlreadyInsideError(Exception):
    """Se lanza cuando una placa intenta entrar teniendo ya un ticket activo adentro."""


class VehicleNotInsideError(Exception):
    """Se lanza en la barrera de salida si la placa no está registrada adentro."""


class TicketNotValidatedError(Exception):
    """Se lanza si el vehículo intenta salir sin haber validado su recibo en kiosco."""


class ExitGracePeriodExpiredError(Exception):
    """Se lanza si superó los minutos de gracia entre validar en kiosco y salir."""


# Estados en los que el vehículo sigue ocupando físicamente un espacio adentro.
INSIDE_STATUSES = (TicketStatus.ACTIVE, TicketStatus.VALIDATED)


def _ensure_utc(dt: datetime) -> datetime:
    """Garantiza zona horaria UTC para comparaciones seguras de fechas."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def get_or_create_config(db: Session) -> ParkingConfig:
    """Obtiene la configuración comercial actual o crea la configuración semilla."""
    config = db.scalar(select(ParkingConfig).limit(1))
    if config is None:
        config = ParkingConfig()
        db.add(config)
        db.commit()
        db.refresh(config)
    return config


def update_parking_config(
    db: Session,
    payload: ParkingConfigUpdateRequest,
) -> ParkingConfig:
    """Actualiza las tarifas, cupos y parámetros del negocio."""
    config = get_or_create_config(db)
    config.business_name = payload.business_name.strip()
    config.total_spaces = payload.total_spaces
    config.hourly_rate_cop = payload.hourly_rate_cop
    config.gym_free_hours = payload.gym_free_hours
    config.exit_grace_minutes = payload.exit_grace_minutes
    db.commit()
    db.refresh(config)
    return config


def count_occupied_spaces(db: Session) -> int:
    """Cuenta cuántos vehículos siguen físicamente dentro del parqueadero."""
    statement = (
        select(func.count())
        .select_from(ParkingTicket)
        .where(ParkingTicket.status.in_(INSIDE_STATUSES))
    )
    return db.scalar(statement) or 0


def get_parking_status(db: Session) -> ParkingStatusResponse:
    """Calcula la disponibilidad en vivo para el tablero o display exterior."""
    config = get_or_create_config(db)
    occupied = count_occupied_spaces(db)
    available = max(0, config.total_spaces - occupied)

    return ParkingStatusResponse(
        business_name=config.business_name,
        total_spaces=config.total_spaces,
        occupied_spaces=occupied,
        available_spaces=available,
        hourly_rate_cop=config.hourly_rate_cop,
        gym_free_hours=config.gym_free_hours,
        is_full=available == 0,
    )


def register_vehicle_entry(db: Session, raw_plate: str) -> ParkingTicket:
    """Registra la entrada de un vehículo verificando formato, duplicados y cupo."""
    plate = normalize_and_validate_plate(raw_plate)

    existing_ticket = db.scalar(
        select(ParkingTicket).where(
            ParkingTicket.plate == plate,
            ParkingTicket.status.in_(INSIDE_STATUSES),
        )
    )
    if existing_ticket is not None:
        raise VehicleAlreadyInsideError(
            f"El vehículo con placa {plate} ya se encuentra dentro del parqueadero."
        )

    config = get_or_create_config(db)
    occupied = count_occupied_spaces(db)
    if occupied >= config.total_spaces:
        raise ParkingFullError(
            "El parqueadero está lleno. No hay cupos disponibles en este momento."
        )

    ticket = ParkingTicket(plate=plate, status=TicketStatus.ACTIVE)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def process_vehicle_exit(
    db: Session,
    raw_plate: str,
    current_time: datetime | None = None,
) -> TicketExitResponse:
    """Verifica validación y tiempo de gracia; abre barrera y libera 1 cupo."""
    plate = normalize_and_validate_plate(raw_plate)
    now = _ensure_utc(current_time or datetime.now(UTC))

    ticket = db.scalar(
        select(ParkingTicket).where(
            ParkingTicket.plate == plate,
            ParkingTicket.status.in_(INSIDE_STATUSES),
        )
    )
    if ticket is None:
        raise VehicleNotInsideError(
            f"No hay ningún vehículo registrado adentro con la placa {plate}."
        )

    if ticket.status == TicketStatus.ACTIVE or ticket.validated_at is None:
        raise TicketNotValidatedError(
            f"Salida denegada: la placa {plate} debe validar su recibo en el kiosco."
        )

    config = get_or_create_config(db)
    validated_at = _ensure_utc(ticket.validated_at)
    grace_limit = timedelta(minutes=config.exit_grace_minutes)

    if (now - validated_at) > grace_limit:
        # Venció el tiempo de gracia: vuelve a ACTIVE para liquidar excedente en kiosco
        ticket.status = TicketStatus.ACTIVE
        db.commit()
        raise ExitGracePeriodExpiredError(
            f"Superó los {config.exit_grace_minutes} minutos de gracia para salir. "
            "Regrese al kiosco para validar/pagar el tiempo excedente."
        )

    ticket.status = TicketStatus.EXITED
    ticket.exit_time = now
    db.commit()
    db.refresh(ticket)

    current_status = get_parking_status(db)
    return TicketExitResponse(
        ticket_id=ticket.id,
        plate=ticket.plate,
        status=ticket.status,
        entry_time=ticket.entry_time,
        validated_at=validated_at,
        exit_time=now,
        total_paid_cop=ticket.amount_paid_cop,
        available_spaces=current_status.available_spaces,
        barrier_opened=True,
        message="Barrera abierta. Cupo liberado, buen viaje.",
    )
