"""US-00: the seed loads two known businesses and is safe to run twice."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.modules.business.models import Business, Service, StaffMember
from app.modules.enquiries.models import Enquiry
from app.seed import seed_all
from app.shared.clock import FixedClock
from app.shared.tenancy import set_tenant

from .conftest import DENTAL, SALON


def counts(factory: sessionmaker[Session], business_id: int) -> tuple[int, int, int]:
    with factory() as session:
        set_tenant(session, business_id)
        services = session.scalar(select(func.count()).select_from(Service)) or 0
        staff = session.scalar(select(func.count()).select_from(StaffMember)) or 0
        enquiries = session.scalar(select(func.count()).select_from(Enquiry)) or 0
        return services, staff, enquiries


def test_seed_loads_expected_counts(
    session_factory: sessionmaker[Session], dental_id: int, salon_id: int
) -> None:
    with session_factory() as session:
        slugs = set(session.scalars(select(Business.slug)))
    assert slugs == {DENTAL, SALON}
    assert counts(session_factory, dental_id) == (6, 3, 10)
    assert counts(session_factory, salon_id) == (5, 3, 10)


def test_seed_is_idempotent(
    session_factory: sessionmaker[Session], clock: FixedClock, dental_id: int, salon_id: int
) -> None:
    seed_all(session_factory, clock)
    assert counts(session_factory, dental_id) == (6, 3, 10)
    assert counts(session_factory, salon_id) == (5, 3, 10)
