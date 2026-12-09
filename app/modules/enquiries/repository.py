from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Enquiry


def insert(session: Session, enquiry: Enquiry) -> Enquiry:
    session.add(enquiry)
    session.flush()
    return enquiry


def by_id(session: Session, enquiry_id: int) -> Enquiry | None:
    # A query, not session.get(), so the tenant filter always applies.
    return session.scalars(select(Enquiry).where(Enquiry.id == enquiry_id)).first()


def newest_first(session: Session, limit: int, offset: int) -> list[Enquiry]:
    query = (
        select(Enquiry)
        .order_by(Enquiry.received_at.desc(), Enquiry.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(query))


def count_by_status(session: Session) -> dict[str, int]:
    query = select(Enquiry.status, func.count()).group_by(Enquiry.status)
    return {status: count for status, count in session.execute(query)}


def count_all(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Enquiry)) or 0
