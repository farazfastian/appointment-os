"""US-17 at the service level: seeded slots and the free-slot search."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.modules import booking
from app.modules.booking.models import Slot
from app.modules.business import list_services, list_staff
from app.modules.enquiries import list_enquiries
from app.modules.governance import Actor
from app.shared.clock import FixedClock
from app.shared.tenancy import set_tenant
from tests.conftest import NOW

KARACHI = ZoneInfo("Asia/Karachi")
WEDNESDAY = date(2026, 12, 9)  # NOW is Tuesday 2026-12-08, 12:00 in Karachi


def _service_id(session: Session, name: str) -> int:
    return next(s.id for s in list_services(session) if s.name == name)


def _staff_id(session: Session, name: str) -> int:
    return next(s.id for s in list_staff(session) if s.display_name == name)


def _local(value: datetime) -> datetime:
    return value.astimezone(KARACHI)


def _at(day: date, hhmm: str) -> datetime:
    hour, minute = (int(part) for part in hhmm.split(":"))
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=KARACHI).astimezone(UTC)


def test_seed_makes_slots_within_opening_hours(dental_session: Session) -> None:
    slots = list(dental_session.scalars(select(Slot)))
    practitioners = {s.id for s in list_staff(dental_session) if s.role == "practitioner"}
    today = _local(NOW).date()

    assert slots
    assert {s.staff_id for s in slots} == practitioners  # the receptionist gets none
    for slot in slots:
        start, end = _local(slot.starts_at), _local(slot.ends_at)
        assert end - start == timedelta(minutes=30)
        assert start.weekday() != 6  # Bright Smile is closed on Sunday
        assert start.strftime("%H:%M") >= "09:00"
        assert end.strftime("%H:%M") <= "19:00"
        assert today <= start.date() < today + timedelta(days=21)
        assert slot.appointment_id is None


def test_free_slots_need_enough_back_to_back_blocks(dental_session: Session) -> None:
    clock = FixedClock(NOW)
    dentist_a = _staff_id(dental_session, "Dentist A")
    enquiry = list_enquiries(dental_session, limit=1, offset=0)[0]
    booking.book_slot(
        dental_session,
        staff_id=dentist_a,
        service_id=_service_id(dental_session, "Dental consultation"),
        starts_at=_at(WEDNESDAY, "10:30"),
        customer_id=enquiry.customer_id,
        enquiry_id=enquiry.id,
        actor=Actor.system(),
        clock=clock,
    )

    cleaning = _service_id(dental_session, "Teeth cleaning")  # 45 minutes: two blocks
    free = booking.find_free_slots(
        dental_session, service_id=cleaning, on=WEDNESDAY, time_of_day=None, clock=clock
    )
    starts_a = {_local(s.starts_at).strftime("%H:%M") for s in free if s.staff_id == dentist_a}

    assert "10:00" not in starts_a  # its second block, 10:30, is taken
    assert "10:30" not in starts_a  # taken
    assert "11:00" in starts_a
    assert "18:00" in starts_a  # 18:00 and 18:30 are both free
    assert "18:30" not in starts_a  # only one block left before closing
    for slot in free:
        assert slot.ends_at - slot.starts_at == timedelta(minutes=45)


@pytest.mark.parametrize(
    ("time_of_day", "low", "high"),
    [("morning", "00:00", "11:59"), ("afternoon", "12:00", "16:59"), ("evening", "17:00", "23:59")],
)
def test_free_slots_filter_by_time_of_day(
    dental_session: Session, time_of_day: str, low: str, high: str
) -> None:
    consultation = _service_id(dental_session, "Dental consultation")
    free = booking.find_free_slots(
        dental_session,
        service_id=consultation,
        on=WEDNESDAY,
        time_of_day=time_of_day,
        clock=FixedClock(NOW),
    )
    assert free
    for slot in free:
        assert low <= _local(slot.starts_at).strftime("%H:%M") <= high


def test_free_slots_with_any_time_of_day_return_the_whole_day(dental_session: Session) -> None:
    consultation = _service_id(dental_session, "Dental consultation")
    clock = FixedClock(NOW)
    every = booking.find_free_slots(
        dental_session, service_id=consultation, on=WEDNESDAY, time_of_day=None, clock=clock
    )
    any_time = booking.find_free_slots(
        dental_session, service_id=consultation, on=WEDNESDAY, time_of_day="any", clock=clock
    )
    assert every == any_time
    assert len(every) == 2 * 20  # two dentists, 09:00 to 19:00 in 30-minute blocks


def test_free_slots_never_start_in_the_past(dental_session: Session) -> None:
    consultation = _service_id(dental_session, "Dental consultation")
    free = booking.find_free_slots(
        dental_session,
        service_id=consultation,
        on=_local(NOW).date(),
        time_of_day=None,
        clock=FixedClock(NOW),
    )
    assert free
    assert all(slot.starts_at > NOW for slot in free)


def test_free_slots_stay_within_business(
    session_factory: sessionmaker[Session], dental_id: int, salon_id: int
) -> None:
    with session_factory() as dental:
        set_tenant(dental, dental_id)
        dental_service = _service_id(dental, "Dental consultation")
    with session_factory() as salon:
        set_tenant(salon, salon_id)
        salon_staff = {s.id for s in list_staff(salon)}
        salon_service = next(s.id for s in list_services(salon))
        clock = FixedClock(NOW)

        free = booking.find_free_slots(
            salon, service_id=salon_service, on=WEDNESDAY, time_of_day=None, clock=clock
        )
        assert free
        assert {s.staff_id for s in free} <= salon_staff

        with pytest.raises(booking.InvalidBooking) as refused:
            booking.find_free_slots(
                salon, service_id=dental_service, on=WEDNESDAY, time_of_day=None, clock=clock
            )
        assert "service_id" in refused.value.fields
