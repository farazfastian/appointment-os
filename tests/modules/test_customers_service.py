"""US-03: recognise a returning customer, within one business only."""

from sqlalchemy.orm import Session

from app.modules.customers import find_or_create_customer
from app.modules.governance import Actor, list_events_for
from app.shared.clock import FixedClock


def _find(session: Session, clock: FixedClock, name: str, email: str | None, phone: str | None):
    return find_or_create_customer(
        session, full_name=name, email=email, phone=phone, actor=Actor.customer(), clock=clock
    )


def test_match_by_email_case_insensitive(dental_session: Session, clock: FixedClock) -> None:
    first = _find(dental_session, clock, "Test Patient", "a@example.com", None)
    second = _find(dental_session, clock, "Someone Else", "A@Example.com", None)
    assert first.created
    assert not second.created
    assert second.customer.id == first.customer.id


def test_match_by_phone_and_name(dental_session: Session, clock: FixedClock) -> None:
    first = _find(dental_session, clock, "Test Patient", None, "+923001234567")
    second = _find(dental_session, clock, "  test   PATIENT ", "new@example.com", "+923001234567")
    assert not second.created
    assert second.customer.id == first.customer.id


def test_same_phone_different_name_creates_customer(
    dental_session: Session, clock: FixedClock
) -> None:
    first = _find(dental_session, clock, "Test Parent", None, "+923001234567")
    second = _find(dental_session, clock, "Test Child", None, "+923001234567")
    assert second.created
    assert second.customer.id != first.customer.id


def test_creates_customer_when_no_match(dental_session: Session, clock: FixedClock) -> None:
    first = _find(dental_session, clock, "Test Patient", "a@example.com", "+923001234567")
    second = _find(dental_session, clock, "Test Patient", "b@example.com", "+923009999999")
    assert second.created
    assert second.customer.id != first.customer.id


def test_matched_customer_details_not_overwritten(
    dental_session: Session, clock: FixedClock
) -> None:
    first = _find(dental_session, clock, "Test Patient", "a@example.com", None)
    second = _find(dental_session, clock, "Renamed Patient", "a@example.com", "+923001234567")
    assert second.customer == first.customer


def test_match_is_audited_without_personal_data(dental_session: Session, clock: FixedClock) -> None:
    first = _find(dental_session, clock, "Test Patient", "a@example.com", None)
    _find(dental_session, clock, "Test Patient", "a@example.com", None)
    events = list_events_for(dental_session, "customer", first.customer.id)
    assert [e.action for e in events] == ["customer.created", "customer.matched"]
    assert events[1].details == {"matched_by": "email"}
    for event in events:
        assert "a@example.com" not in str(event.details)
        assert "Test Patient" not in str(event.details)
