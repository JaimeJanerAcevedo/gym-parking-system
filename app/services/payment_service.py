"""Motor de tarifas ('hora o fracción'), validación de Gym y control antifraude."""

import math
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import MAX_GYM_CODE_ATTEMPTS
from app.models.gym_member import GymMember
from app.models.parking_ticket import ParkingTicket, TicketStatus
from app.schemas.parking import normalize_and_validate_plate
from app.schemas.payment import TicketValidationResponse
from app.services.parking_service import INSIDE_STATUSES, get_or_create_config


class ActiveTicketNotFoundError(Exception):
    """No existe un vehículo actualmente adentro con la placa indicada."""


class TicketAlreadyValidatedError(Exception):
    """El ticket ya fue validado/pagado previamente en el kiosco."""


class GymAttemptsExceededError(Exception):
    """Se agotaron los 3 intentos de código de gimnasio para este ticket."""


class InvalidGymCodeError(Exception):
    """El código de gimnasio ingresado no existe."""


class InactiveGymMembershipError(Exception):
    """El afiliado existe, pero su mensualidad del gimnasio está vencida/inactiva."""


@dataclass(frozen=True)
class FeeBreakdown:
    """Resultado matemático puro del cálculo de tarifa por hora o fracción."""

    elapsed_minutes: int
    billed_hours: int
    free_hours_applied: int
    chargeable_hours: int
    amount_cop: int


def _ensure_utc(dt: datetime) -> datetime:
    """Garantiza zona horaria UTC (SQLite puede devolver datetimes sin tzinfo)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def calculate_fee_breakdown(
    entry_time: datetime,
    current_time: datetime,
    hourly_rate_cop: int,
    gym_free_hours: int,
    is_gym_member: bool,
) -> FeeBreakdown:
    """Calcula el cobro por hora o fracción (mínimo 1 hora; 2h gratis para Gym)."""
    start = _ensure_utc(entry_time)
    end = _ensure_utc(current_time)

    elapsed_seconds = max(0.0, (end - start).total_seconds())
    elapsed_minutes = int(elapsed_seconds // 60)

    # Regla colombiana estándar: hora o fracción redondeando hacia arriba (mínimo 1h).
    billed_hours = max(1, math.ceil(elapsed_seconds / 3600))

    free_hours = min(billed_hours, gym_free_hours) if is_gym_member else 0
    chargeable_hours = max(0, billed_hours - free_hours)
    amount_cop = chargeable_hours * hourly_rate_cop

    return FeeBreakdown(
        elapsed_minutes=elapsed_minutes,
        billed_hours=billed_hours,
        free_hours_applied=free_hours,
        chargeable_hours=chargeable_hours,
        amount_cop=amount_cop,
    )


def _verify_gym_membership(
    db: Session,
    ticket: ParkingTicket,
    gym_member_code: str,
) -> GymMember:
    """Valida el código del Gym aplicando bloqueo antifraude tras 3 fallos."""
    if ticket.failed_gym_attempts >= MAX_GYM_CODE_ATTEMPTS:
        raise GymAttemptsExceededError(
            "Se bloqueó el ingreso de códigos de gimnasio para este ticket por "
            f"superar {MAX_GYM_CODE_ATTEMPTS} intentos fallidos. Liquide sin código."
        )

    code = gym_member_code.strip().upper()
    member = db.scalar(select(GymMember).where(GymMember.member_code == code))

    if member is None:
        ticket.failed_gym_attempts += 1
        db.commit()
        remaining = MAX_GYM_CODE_ATTEMPTS - ticket.failed_gym_attempts
        if remaining > 0:
            raise InvalidGymCodeError(
                f"Código de gimnasio inválido. Intentos restantes: {remaining}."
            )
        raise InvalidGymCodeError(
            "Código de gimnasio inválido. Ha agotado los 3 intentos permitidos; "
            "debe liquidar tarifa regular sin código."
        )

    if not member.is_active:
        raise InactiveGymMembershipError(
            f"El afiliado {member.full_name} ({member.member_code}) no tiene activa "
            "su mensualidad del gimnasio. No aplica el beneficio de horas gratis."
        )

    return member


def validate_and_pay_ticket(
    db: Session,
    raw_plate: str,
    gym_member_code: str | None = None,
    current_time: datetime | None = None,
) -> TicketValidationResponse:
    """Liquida el ticket en kiosco y autoriza la salida (incluso si el cobro es 0)."""
    plate = normalize_and_validate_plate(raw_plate)
    now = _ensure_utc(current_time or datetime.now(UTC))

    ticket = db.scalar(
        select(ParkingTicket).where(
            ParkingTicket.plate == plate,
            ParkingTicket.status.in_(INSIDE_STATUSES),
        )
    )
    if ticket is None:
        raise ActiveTicketNotFoundError(
            f"No se encontró un vehículo activo con placa {plate} en el parqueadero."
        )

    if ticket.status == TicketStatus.VALIDATED:
        raise TicketAlreadyValidatedError(
            f"El ticket de la placa {plate} ya fue validado y está listo para salir."
        )

    applied_code: str | None = ticket.gym_member_code
    is_gym_member = ticket.is_gym_member
    if gym_member_code:
        member = _verify_gym_membership(db, ticket, gym_member_code)
        is_gym_member = True
        applied_code = member.member_code

    config = get_or_create_config(db)
    breakdown = calculate_fee_breakdown(
        entry_time=ticket.entry_time,
        current_time=now,
        hourly_rate_cop=config.hourly_rate_cop,
        gym_free_hours=config.gym_free_hours,
        is_gym_member=is_gym_member,
    )

    # Si revalida tras vencer los 15 min de gracia, descuenta lo que ya había pagado.
    already_paid = ticket.amount_paid_cop
    additional_due_cop = max(0, breakdown.amount_cop - already_paid)
    accumulated_paid_cop = already_paid + additional_due_cop

    ticket.status = TicketStatus.VALIDATED
    ticket.validated_at = now
    ticket.is_gym_member = is_gym_member
    ticket.gym_member_code = applied_code
    ticket.amount_paid_cop = accumulated_paid_cop
    db.commit()
    db.refresh(ticket)

    if additional_due_cop == 0:
        msg = (
            "Recibo validado sin saldo pendiente ($0 COP). "
            "Barrera de salida autorizada."
        )
    else:
        msg = (
            f"Pago procesado por ${additional_due_cop} COP. "
            "Barrera de salida autorizada."
        )

    return TicketValidationResponse(
        ticket_id=ticket.id,
        plate=ticket.plate,
        status=ticket.status,
        entry_time=ticket.entry_time,
        validated_at=now,
        elapsed_minutes=breakdown.elapsed_minutes,
        billed_hours=breakdown.billed_hours,
        free_hours_applied=breakdown.free_hours_applied,
        chargeable_hours=breakdown.chargeable_hours,
        amount_paid_cop=additional_due_cop,
        total_ticket_paid_cop=accumulated_paid_cop,
        is_gym_member=is_gym_member,
        gym_member_code=applied_code,
        message=msg,
    )
