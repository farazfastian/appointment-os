"""Booking module: practitioners' slots and appointments (Phase 2). Public interface below."""

from .schemas import AppointmentRead, FreeSlot, TimeOfDayFilter
from .service import (
    InvalidBooking,
    SlotTaken,
    appointment_for_enquiry,
    book_slot,
    find_free_slots,
    generate_slots,
    has_slots,
)

__all__ = [
    "AppointmentRead",
    "FreeSlot",
    "InvalidBooking",
    "SlotTaken",
    "TimeOfDayFilter",
    "appointment_for_enquiry",
    "book_slot",
    "find_free_slots",
    "generate_slots",
    "has_slots",
]
