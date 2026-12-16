"""Slots and booking (US-17).

Slots are pre-made 30-minute blocks per practitioner, inside opening hours. A service takes
as many back-to-back free blocks of one practitioner as its duration needs. Callers own the
transaction: services flush but never commit.
"""

import math
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modules import business
from app.modules.governance import Actor, record_audit_event
from app.shared.clock import Clock
from app.shared.errors import DomainError

from . import repository
from .models import Appointment, Slot
from .schemas import AppointmentRead, FreeSlot

BLOCK = timedelta(minutes=30)
SLOT_DAYS = 21
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
PRACTITIONER = "practitioner"

# Time of day by the start time, in the business's timezone (same bands as enquiries).
_BANDS = {"morning": (time(0, 0), time(12, 0)), "afternoon": (time(12, 0), time(17, 0))}


class InvalidBooking(DomainError):
    status_code = 422
    code = "validation_error"

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message, fields={field: message})


class SlotTaken(DomainError):
    status_code = 409
    code = "slot_taken"


def generate_slots(session: Session, *, start: date, days: int = SLOT_DAYS) -> int:
    """Make 30-minute blocks for every practitioner, inside opening hours. Returns the count."""
    biz = business.current_business(session)
    zone = ZoneInfo(biz.timezone)
    practitioners = [s.id for s in business.list_staff(session) if s.role == PRACTITIONER]
    slots: list[Slot] = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        hours = biz.opening_hours.get(WEEKDAYS[day.weekday()])
        if not hours:
            continue
        opens = _utc(day, time.fromisoformat(hours[0]), zone)
        closes = _utc(day, time.fromisoformat(hours[1]), zone)
        for staff_id in practitioners:
            at = opens
            while at + BLOCK <= closes:
                slots.append(Slot(staff_id=staff_id, starts_at=at, ends_at=at + BLOCK))
                at += BLOCK
    repository.add_slots(session, slots)
    return len(slots)


def has_slots(session: Session) -> bool:
    return repository.any_slot(session)


def find_free_slots(
    session: Session,
    *,
    service_id: int,
    on: date,
    time_of_day: str | None,
    clock: Clock,
) -> list[FreeSlot]:
    """Starts on a local date where one practitioner has enough back-to-back free blocks."""
    service = _service_or_422(session, service_id)
    zone = ZoneInfo(business.current_business(session).timezone)
    needed = _blocks_needed(service.duration_minutes)
    names = {s.id: s.display_name for s in business.list_staff(session)}
    day_start = _utc(on, time(0, 0), zone)
    blocks = repository.slots_between(session, day_start, day_start + timedelta(days=1))

    free: list[FreeSlot] = []
    for i, first in enumerate(blocks):
        run = blocks[i : i + needed]
        if len(run) < needed or first.starts_at <= clock.now():
            continue
        if not _is_free_run(run, first.staff_id):
            continue
        if not _in_band(first.starts_at.astimezone(zone).time(), time_of_day):
            continue
        free.append(
            FreeSlot(
                staff_id=first.staff_id,
                staff_name=names.get(first.staff_id, f"Staff #{first.staff_id}"),
                starts_at=first.starts_at,
                ends_at=first.starts_at + timedelta(minutes=service.duration_minutes),
            )
        )
    return sorted(free, key=lambda s: (s.starts_at, s.staff_name))


def book_slot(
    session: Session,
    *,
    staff_id: int,
    service_id: int,
    starts_at: datetime,
    customer_id: int,
    enquiry_id: int,
    actor: Actor,
    clock: Clock,
) -> AppointmentRead:
    """Book a practitioner's blocks for a service. 409 if any block is already taken."""
    practitioners = {s.id for s in business.list_staff(session) if s.role == PRACTITIONER}
    if staff_id not in practitioners:
        raise InvalidBooking("practitioner_id", "Choose a practitioner of this business.")
    service = _service_or_422(session, service_id)
    starts_at = starts_at.astimezone(UTC)
    if starts_at <= clock.now():
        raise InvalidBooking("starts_at", "Choose a start time in the future.")

    needed = _blocks_needed(service.duration_minutes)
    run = repository.slots_between(
        session, starts_at, starts_at + needed * BLOCK, staff_id=staff_id
    )
    if len(run) != needed or run[0].starts_at != starts_at or not _back_to_back(run):
        raise InvalidBooking(
            "starts_at", "That start isn't a free slot with enough time for this service."
        )
    if any(block.appointment_id is not None for block in run):
        raise SlotTaken("That slot has just been taken. Choose another.")

    appointment = repository.insert_appointment(
        session,
        Appointment(
            enquiry_id=enquiry_id,
            customer_id=customer_id,
            service_id=service.id,
            staff_id=staff_id,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=service.duration_minutes),
            status="booked",
        ),
    )
    for block in run:
        block.appointment_id = appointment.id
    session.flush()
    record_audit_event(
        session,
        actor=actor,
        action="appointment.booked",
        entity_type="appointment",
        entity_id=appointment.id,
        occurred_at=clock.now(),
        details={"enquiry_id": enquiry_id, "service_id": service.id, "staff_id": staff_id},
    )
    return AppointmentRead.model_validate(appointment)


def appointment_for_enquiry(session: Session, enquiry_id: int) -> AppointmentRead | None:
    appointment = repository.appointment_for_enquiry(session, enquiry_id)
    return AppointmentRead.model_validate(appointment) if appointment else None


def _service_or_422(session: Session, service_id: int) -> business.ServiceRead:
    service = business.get_active_service(session, service_id)
    if service is None:
        raise InvalidBooking("service_id", "Choose a service this business offers.")
    return service


def _blocks_needed(duration_minutes: int) -> int:
    return max(1, math.ceil(duration_minutes / 30))


def _back_to_back(run: list[Slot]) -> bool:
    return all(a.ends_at == b.starts_at for a, b in pairwise(run))


def _is_free_run(run: list[Slot], staff_id: int) -> bool:
    return (
        all(block.staff_id == staff_id for block in run)
        and all(block.appointment_id is None for block in run)
        and _back_to_back(run)
    )


def _in_band(start: time, time_of_day: str | None) -> bool:
    if time_of_day in (None, "any"):
        return True
    if time_of_day == "evening":
        return start >= time(17, 0)
    low, high = _BANDS[time_of_day]
    return low <= start < high


def _utc(day: date, at: time, zone: ZoneInfo) -> datetime:
    return datetime.combine(day, at, tzinfo=zone).astimezone(UTC)
