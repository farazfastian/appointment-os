"""US-19 tenancy: a stored slot proposal is invisible to another business (ADR-0006)."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.modules.booking import latest_proposal_for_enquiry
from app.modules.booking.models import SlotProposal
from app.modules.business import list_services, list_staff
from app.modules.enquiries.models import Enquiry
from app.shared.clock import FixedClock
from app.shared.tenancy import set_tenant


def test_slot_proposals_stay_within_their_business(
    session_factory: sessionmaker[Session], dental_id: int, salon_id: int, clock: FixedClock
) -> None:
    with session_factory() as session:
        set_tenant(session, dental_id)
        enquiry_id = session.scalars(select(Enquiry.id)).first()
        assert enquiry_id is not None
        practitioner = next(s for s in list_staff(session) if s.role == "practitioner")
        session.add(
            SlotProposal(
                enquiry_id=enquiry_id,
                service_id=list_services(session)[0].id,
                staff_id=practitioner.id,
                starts_at=clock.now() + timedelta(days=1),
                status="proposed",
                injection_suspected=False,
                model="fake",
                prompt_version="v1",
                created_at=clock.now(),
            )
        )
        session.commit()
        assert latest_proposal_for_enquiry(session, enquiry_id) is not None

    with session_factory() as session:
        set_tenant(session, salon_id)
        assert session.scalars(select(SlotProposal)).all() == []
        assert latest_proposal_for_enquiry(session, enquiry_id) is None
