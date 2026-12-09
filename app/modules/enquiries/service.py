"""Enquiry capture and the staff inbox.

Callers own the transaction: services flush but never commit, so an enquiry and its
audit event are saved together or not at all.
"""

from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modules import business, customers
from app.modules.governance import Actor, record_audit_event
from app.shared.clock import Clock
from app.shared.errors import DomainError

from . import repository
from .models import Enquiry, EnquiryChannel, EnquiryStatus, TimeOfDay
from .schemas import EnquiryCreate, EnquiryRead

MAX_DAYS_AHEAD = 180


class InvalidEnquiry(DomainError):
    status_code = 422
    code = "validation_error"

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message, fields={field: message})


def create_enquiry(
    session: Session,
    data: EnquiryCreate,
    *,
    channel: EnquiryChannel,
    actor: Actor,
    clock: Clock,
) -> EnquiryRead:
    _check_rules(session, data, clock)
    customer = customers.find_or_create_customer(
        session,
        full_name=data.full_name,
        email=data.email,
        phone=data.phone,
        actor=actor,
        clock=clock,
    ).customer
    now = clock.now()
    enquiry = repository.insert(
        session,
        Enquiry(
            customer_id=customer.id,
            channel=channel.value,
            message=data.message,
            preferred_service_id=data.preferred_service_id,
            preferred_date=data.preferred_date,
            preferred_time_of_day=(
                data.preferred_time_of_day.value if data.preferred_time_of_day else None
            ),
            status=EnquiryStatus.NEW.value,
            received_at=now,
            status_changed_at=now,
        ),
    )
    record_audit_event(
        session,
        actor=actor,
        action="enquiry.created",
        entity_type="enquiry",
        entity_id=enquiry.id,
        occurred_at=now,
        details={"channel": channel.value},
    )
    return _to_read([enquiry], session)[0]


def _check_rules(session: Session, data: EnquiryCreate, clock: Clock) -> None:
    """Rules that need the business or the clock, so they can't live on the schema."""
    service_id = data.preferred_service_id
    if service_id is not None and business.get_active_service(session, service_id) is None:
        raise InvalidEnquiry("preferred_service_id", "That service isn't offered by this business.")
    if data.preferred_date is not None:
        today = _business_today(session, clock)
        if data.preferred_date < today:
            raise InvalidEnquiry("preferred_date", "Choose today or a later date.")
        if data.preferred_date > today + timedelta(days=MAX_DAYS_AHEAD):
            raise InvalidEnquiry(
                "preferred_date", f"Choose a date within the next {MAX_DAYS_AHEAD} days."
            )


def _business_today(session: Session, clock: Clock) -> date:
    timezone = ZoneInfo(business.current_business(session).timezone)
    return clock.now().astimezone(timezone).date()


def list_enquiries(session: Session, *, limit: int = 100, offset: int = 0) -> list[EnquiryRead]:
    return _to_read(repository.newest_first(session, limit, offset), session)


def status_counts(session: Session) -> dict[EnquiryStatus, int]:
    counts = repository.count_by_status(session)
    return {status: counts.get(status.value, 0) for status in EnquiryStatus}


def count_enquiries(session: Session) -> int:
    return repository.count_all(session)


def _to_read(rows: list[Enquiry], session: Session) -> list[EnquiryRead]:
    names = customers.get_customers(session, {row.customer_id for row in rows})
    service_names: dict[int, str] = {}
    for service_id in {row.preferred_service_id for row in rows} - {None}:
        assert service_id is not None
        service = business.get_service(session, service_id)
        if service is not None:
            service_names[service_id] = service.name
    return [
        EnquiryRead(
            id=row.id,
            reference=f"ENQ-{row.id:05d}",
            customer_id=row.customer_id,
            customer_name=names[row.customer_id].full_name,
            channel=EnquiryChannel(row.channel),
            message=row.message,
            preferred_service_id=row.preferred_service_id,
            preferred_service_name=(
                service_names.get(row.preferred_service_id) if row.preferred_service_id else None
            ),
            preferred_date=row.preferred_date,
            preferred_time_of_day=(
                TimeOfDay(row.preferred_time_of_day) if row.preferred_time_of_day else None
            ),
            status=EnquiryStatus(row.status),
            received_at=row.received_at,
            status_changed_at=row.status_changed_at,
        )
        for row in rows
    ]
