"""US-01, US-02 and US-10 at the service level."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.modules.business.models import Service
from app.modules.customers import get_customers
from app.modules.enquiries import (
    EnquiryChannel,
    EnquiryCreate,
    EnquiryRead,
    InvalidEnquiry,
    create_enquiry,
)
from app.modules.governance import Actor, ActorType, list_events_for
from app.shared.clock import FixedClock
from app.shared.tenancy import set_tenant


def test_create_enquiry_valid(dental_session: Session, clock: FixedClock) -> None:
    data = EnquiryCreate(full_name="Test Patient", email="p@example.com", message="Need a check-up")
    enquiry = create_enquiry(
        dental_session, data, channel=EnquiryChannel.WEB_FORM, actor=Actor.customer(), clock=clock
    )
    assert enquiry.status == "new"
    assert enquiry.received_at == clock.now()


def test_create_writes_audit_event(dental_session: Session, clock: FixedClock) -> None:
    data = EnquiryCreate(full_name="Test Patient", email="p@example.com", message="Need a check-up")
    enquiry = create_enquiry(
        dental_session, data, channel=EnquiryChannel.WEB_FORM, actor=Actor.customer(), clock=clock
    )
    events = list_events_for(dental_session, "enquiry", enquiry.id)
    assert [e.action for e in events] == ["enquiry.created"]
    assert events[0].actor_type == ActorType.CUSTOMER
    assert events[0].details == {"channel": "web_form"}


def _submit(session: Session, clock: FixedClock, **fields: Any) -> EnquiryRead:
    data = EnquiryCreate(
        full_name="Test Patient", email="p@example.com", message="Need a check-up", **fields
    )
    return create_enquiry(
        session, data, channel=EnquiryChannel.WEB_FORM, actor=Actor.customer(), clock=clock
    )


def test_phone_stored_in_international_form(dental_session: Session, clock: FixedClock) -> None:
    enquiry = _submit(dental_session, clock, phone="0300 123-4567")
    stored = get_customers(dental_session, {enquiry.customer_id})[enquiry.customer_id]
    assert stored.phone == "+923001234567"


# NOW is 2026-12-08 12:00 in Karachi.
@pytest.mark.parametrize(
    ("preferred", "accepted"),
    [
        (date(2026, 12, 7), False),  # yesterday
        (date(2026, 12, 8), True),  # today
        (date(2027, 6, 6), True),  # 180 days ahead
        (date(2027, 6, 7), False),  # 181 days ahead
    ],
)
def test_preferred_date_window(
    dental_session: Session, clock: FixedClock, preferred: date, accepted: bool
) -> None:
    if accepted:
        assert _submit(dental_session, clock, preferred_date=preferred).preferred_date == preferred
    else:
        with pytest.raises(InvalidEnquiry) as error:
            _submit(dental_session, clock, preferred_date=preferred)
        assert list(error.value.fields) == ["preferred_date"]


def test_preferred_date_uses_business_timezone(dental_session: Session) -> None:
    # 00:30 on 8 December in Karachi is still 7 December in UTC.
    just_after_midnight = FixedClock(datetime(2026, 12, 7, 19, 30, tzinfo=UTC))
    with pytest.raises(InvalidEnquiry):
        _submit(dental_session, just_after_midnight, preferred_date=date(2026, 12, 7))
    accepted = _submit(dental_session, just_after_midnight, preferred_date=date(2026, 12, 8))
    assert accepted.preferred_date == date(2026, 12, 8)


def test_rejects_unknown_service(dental_session: Session, clock: FixedClock) -> None:
    with pytest.raises(InvalidEnquiry) as error:
        _submit(dental_session, clock, preferred_service_id=99_999)
    assert list(error.value.fields) == ["preferred_service_id"]


def test_rejects_inactive_service(dental_session: Session, clock: FixedClock) -> None:
    service = dental_session.scalars(select(Service).where(Service.name == "Teeth cleaning")).one()
    service.is_active = False
    dental_session.flush()
    with pytest.raises(InvalidEnquiry) as error:
        _submit(dental_session, clock, preferred_service_id=service.id)
    assert list(error.value.fields) == ["preferred_service_id"]


def test_rejects_other_business_service(
    session_factory: sessionmaker[Session], dental_session: Session, clock: FixedClock
) -> None:
    from tests.conftest import SALON, business_id

    with session_factory() as salon:
        set_tenant(salon, business_id(session_factory, SALON))
        haircut = salon.scalars(select(Service).where(Service.name == "Haircut")).one()
    with pytest.raises(InvalidEnquiry):
        _submit(dental_session, clock, preferred_service_id=haircut.id)
