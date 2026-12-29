"""Enquiry capture and the staff inbox.

Callers own the transaction: services flush but never commit, so an enquiry and its
audit event are saved together or not at all.
"""

from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modules import booking, business, customers
from app.modules.governance import (
    Actor,
    ActorType,
    list_ai_interactions_for,
    list_events_for,
    record_audit_event,
)
from app.shared.clock import Clock
from app.shared.errors import DomainError, NotFound
from app.shared.llm import LLMClient

from . import repository
from .models import (
    ALLOWED_TRANSITIONS,
    Enquiry,
    EnquiryChannel,
    EnquiryStatus,
    EnquirySuggestion,
    SuggestionStatus,
    TimeOfDay,
)
from .schemas import (
    AICallRead,
    BookingRequest,
    EnquiryCreate,
    EnquiryDetail,
    EnquiryRead,
    HistoryEntry,
    StatusChange,
    SuggestionRead,
)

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


class InvalidTransition(DomainError):
    status_code = 409
    code = "invalid_transition"


def get_enquiry_detail(session: Session, enquiry_id: int) -> EnquiryDetail:
    enquiry = _get_or_404(session, enquiry_id)
    summary = _to_read([enquiry], session)[0]
    customer = customers.get_customers(session, {enquiry.customer_id})[enquiry.customer_id]
    staff_names = {s.id: s.display_name for s in business.list_staff(session)}
    history = [
        HistoryEntry(
            occurred_at=event.occurred_at,
            action=event.action,
            actor=_actor_label(event.actor_type, event.actor_id, staff_names),
            details=event.details,
        )
        for event in list_events_for(session, "enquiry", enquiry.id)
    ]
    return EnquiryDetail(
        **summary.model_dump(),
        customer_email=customer.email,
        customer_phone=customer.phone,
        allowed_next=sorted(ALLOWED_TRANSITIONS[summary.status]),
        history=history,
        suggestion=_latest_suggestion(session, enquiry.id),
        ai_calls=[
            AICallRead(outcome=call.outcome.value, prompt_version=call.prompt_version)
            for call in list_ai_interactions_for(session, "enquiry", enquiry.id)
        ],
        appointment=booking.appointment_for_enquiry(session, enquiry.id),
        slot_proposal=booking.latest_proposal_for_enquiry(session, enquiry.id),
    )


def _latest_suggestion(session: Session, enquiry_id: int) -> SuggestionRead | None:
    suggestion = repository.latest_suggestion(session, enquiry_id)
    return _to_suggestion_read(session, suggestion) if suggestion else None


def _to_suggestion_read(session: Session, s: EnquirySuggestion) -> SuggestionRead:
    service = business.get_service(session, s.service_id) if s.service_id else None
    return SuggestionRead(
        id=s.id,
        status=SuggestionStatus(s.status),
        service_id=s.service_id,
        service_name=service.name if service else None,
        urgency=s.urgency,
        preferred_date=s.preferred_date,
        time_of_day=s.time_of_day,
        summary=s.summary,
        injection_suspected=s.injection_suspected,
        model=s.model,
        prompt_version=s.prompt_version,
        created_at=s.created_at,
    )


def change_status(
    session: Session, enquiry_id: int, change: StatusChange, *, clock: Clock
) -> EnquiryRead:
    """Move an enquiry along the SPEC workflow, as a staff member of this business."""
    enquiry = _get_or_404(session, enquiry_id)
    if change.staff_id not in {s.id for s in business.list_staff(session)}:
        raise InvalidEnquiry("staff_id", "Choose a staff member of this business.")
    current = EnquiryStatus(enquiry.status)
    if change.status not in ALLOWED_TRANSITIONS[current]:
        raise InvalidTransition(f"An enquiry can't move from {current} to {change.status}.")

    now = clock.now()
    enquiry.status = change.status.value
    enquiry.status_changed_at = now
    session.flush()
    record_audit_event(
        session,
        actor=Actor.staff(change.staff_id),
        action="enquiry.status_changed",
        entity_type="enquiry",
        entity_id=enquiry.id,
        occurred_at=now,
        details={"from": current.value, "to": change.status.value},
    )
    return _to_read([enquiry], session)[0]


# Booking implies the customer was reached, so it converts from any open status (US-17).
BOOKABLE = frozenset(
    {
        EnquiryStatus.NEW,
        EnquiryStatus.IN_REVIEW,
        EnquiryStatus.AWAITING_CUSTOMER,
        EnquiryStatus.CONTACTED,
    }
)


def book_enquiry(
    session: Session, enquiry_id: int, request: BookingRequest, *, clock: Clock
) -> booking.AppointmentRead:
    """Book a free slot for an enquiry and mark it converted, in one unit of work."""
    enquiry = _get_or_404(session, enquiry_id)
    if request.staff_id not in {s.id for s in business.list_staff(session)}:
        raise InvalidEnquiry("staff_id", "Choose a staff member of this business.")
    current = EnquiryStatus(enquiry.status)
    if current not in BOOKABLE:
        raise InvalidTransition(f"A {current} enquiry can't be booked.")

    appointment = booking.book_slot(
        session,
        staff_id=request.practitioner_id,
        service_id=request.service_id,
        starts_at=request.starts_at,
        customer_id=enquiry.customer_id,
        enquiry_id=enquiry.id,
        actor=Actor.staff(request.staff_id),
        clock=clock,
    )
    now = clock.now()
    enquiry.status = EnquiryStatus.CONVERTED.value
    enquiry.status_changed_at = now
    session.flush()
    record_audit_event(
        session,
        actor=Actor.staff(request.staff_id),
        action="enquiry.status_changed",
        entity_type="enquiry",
        entity_id=enquiry.id,
        occurred_at=now,
        details={"from": current.value, "to": EnquiryStatus.CONVERTED.value, "via": "booking"},
    )
    return appointment


def propose_slot(
    session: Session, enquiry_id: int, *, staff_id: int, client: LLMClient, clock: Clock
) -> booking.SlotProposalResult:
    """Staff ask the AI to propose one slot (US-19). Stored as a proposal, never booked.

    Raises booking.AIProposalFailed when the model fails; the calls are logged either way,
    so the caller should commit before re-raising.
    """
    enquiry = _get_or_404(session, enquiry_id)
    if staff_id not in {s.id for s in business.list_staff(session)}:
        raise InvalidEnquiry("staff_id", "Choose a staff member of this business.")
    return booking.propose_slot(
        session,
        enquiry_id=enquiry.id,
        message=enquiry.message,
        received_at=enquiry.received_at,
        known_service_id=enquiry.preferred_service_id,
        known_urgency=enquiry.urgency,
        client=client,
        clock=clock,
    )


def _get_or_404(session: Session, enquiry_id: int) -> Enquiry:
    enquiry = repository.by_id(session, enquiry_id)
    if enquiry is None:
        raise NotFound("No such enquiry.")
    return enquiry


def _actor_label(actor_type: ActorType, actor_id: int | None, staff: dict[int, str]) -> str:
    if actor_type == ActorType.STAFF and actor_id is not None:
        return staff.get(actor_id, f"Staff #{actor_id}")
    return actor_type.value.capitalize()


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
            urgency=row.urgency,
            received_at=row.received_at,
            status_changed_at=row.status_changed_at,
        )
        for row in rows
    ]
