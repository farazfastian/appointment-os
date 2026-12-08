"""US-01 and US-10 at the service level."""

from sqlalchemy.orm import Session

from app.modules.enquiries import EnquiryChannel, EnquiryCreate, create_enquiry
from app.modules.governance import Actor, ActorType, list_events_for
from app.shared.clock import FixedClock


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
