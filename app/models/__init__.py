"""Capa Models: exporta todas las entidades ORM para que SQLAlchemy las registre."""

from app.models.gym_member import GymMember
from app.models.parking_config import ParkingConfig
from app.models.parking_ticket import ParkingTicket, TicketStatus

__all__ = [
    "GymMember",
    "ParkingConfig",
    "ParkingTicket",
    "TicketStatus",
]
