"""US-15: ask the AI to suggest fields for an enquiry and store them as a proposal.

The suggestion never changes the enquiry itself; staff decide in US-16 (ADR-0004).
"""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.modules import business
from app.modules.governance import Actor, call_llm, record_audit_event
from app.shared.clock import Clock
from app.shared.errors import DomainError, NotFound
from app.shared.llm import LLMClient, LLMError, LLMRequest, LLMResponse, load_prompt

from . import repository
from .extraction import (
    PROMPT_NAME,
    PROMPT_VERSION,
    Extraction,
    ExtractionContext,
    build_request,
    parse_extraction,
)
from .models import EnquirySuggestion, SuggestionStatus
from .schemas import EnquiryRead, SuggestionDecision, SuggestionRead
from .service import (
    MAX_DAYS_AHEAD,
    InvalidEnquiry,
    _business_today,
    _get_or_404,
    _to_read,
    _to_suggestion_read,
)


class SuggestionAlreadyDecided(DomainError):
    status_code = 409
    code = "suggestion_already_decided"


class AISuggestionFailed(DomainError):
    status_code = 502
    code = "ai_unavailable"


def suggest_fields(
    session: Session, enquiry_id: int, *, staff_id: int, client: LLMClient, clock: Clock
) -> SuggestionRead:
    """Raises AISuggestionFailed when the model is down or its answer fails our checks.

    The AI call is logged either way, so the caller should commit before re-raising.
    """
    enquiry = _get_or_404(session, enquiry_id)
    if staff_id not in {s.id for s in business.list_staff(session)}:
        raise InvalidEnquiry("staff_id", "Choose a staff member of this business.")

    biz = business.current_business(session)
    services = {s.name: s.id for s in business.list_services(session)}
    ctx = ExtractionContext(
        business_name=biz.name,
        timezone=biz.timezone,
        services=tuple(services),
        received_at=enquiry.received_at,
    )
    prompt = load_prompt(PROMPT_NAME, PROMPT_VERSION)
    recorder = _ModelRecorder(client)

    def parse(text: str) -> Extraction:
        return parse_extraction(text, ctx)

    try:
        extraction = call_llm(
            session,
            recorder,
            build_request(prompt, ctx, enquiry.message),
            prompt=prompt,
            purpose="enquiry_extraction",
            entity_type="enquiry",
            entity_id=enquiry.id,
            parse=parse,
            clock=clock,
        )
    except LLMError as error:
        raise AISuggestionFailed(
            f"The AI couldn't suggest fields ({_reason(error.detail)}). "
            "Try again, or fill them in yourself."
        ) from None
    model_name = recorder.model

    now = clock.now()
    suggestion = repository.insert_suggestion(
        session,
        EnquirySuggestion(
            enquiry_id=enquiry.id,
            created_at=now,
            service_id=services.get(extraction.service) if extraction.service else None,
            urgency=extraction.urgency,
            preferred_date=extraction.preferred_date,
            time_of_day=extraction.time_of_day,
            summary=extraction.summary,
            injection_suspected=extraction.injection_suspected,
            model=model_name,
            prompt_version=prompt.version,
        ),
    )
    record_audit_event(
        session,
        actor=Actor.staff(staff_id),
        action="enquiry.ai_suggested",
        entity_type="enquiry",
        entity_id=enquiry.id,
        occurred_at=now,
        details={
            "suggestion_id": suggestion.id,
            "prompt_version": prompt.version,
            "model": model_name,
            "injection_suspected": extraction.injection_suspected,
        },
    )
    return _to_suggestion_read(session, suggestion)


class _ModelRecorder:
    """Passes calls through and remembers which model answered."""

    def __init__(self, client: LLMClient) -> None:
        self.client = client
        self.model = ""

    def complete(self, request: LLMRequest) -> LLMResponse:
        response = self.client.complete(request)
        self.model = response.model
        return response


def _reason(detail: str) -> str:
    """A short reason staff can act on or pass to the builder. Never text or keys."""
    if detail.startswith("http_"):
        return f"provider returned HTTP {detail.removeprefix('http_')}"
    if detail == "invalid_output":
        return "invalid output from the model"
    return detail or "unknown error"


OUTCOME = {
    "accept": SuggestionStatus.ACCEPTED,
    "edit": SuggestionStatus.EDITED,
    "reject": SuggestionStatus.REJECTED,
}


def decide_suggestion(
    session: Session,
    enquiry_id: int,
    suggestion_id: int,
    decision: SuggestionDecision,
    *,
    clock: Clock,
) -> EnquiryRead:
    """US-16: the only way AI-suggested values reach an enquiry is a staff decision (ADR-0004)."""
    enquiry = _get_or_404(session, enquiry_id)
    suggestion = repository.suggestion_by_id(session, suggestion_id)
    if suggestion is None or suggestion.enquiry_id != enquiry.id:
        raise NotFound("No such suggestion for this enquiry.")
    if decision.staff_id not in {s.id for s in business.list_staff(session)}:
        raise InvalidEnquiry("staff_id", "Choose a staff member of this business.")
    if suggestion.status != SuggestionStatus.PROPOSED.value:
        raise SuggestionAlreadyDecided(f"This suggestion was already {suggestion.status}.")

    service_id, urgency = suggestion.service_id, suggestion.urgency
    day, time_of_day = suggestion.preferred_date, suggestion.time_of_day
    changed: list[str] = []
    if decision.decision == "edit":
        if decision.service_id is not None and decision.service_id != service_id:
            service_id = decision.service_id
            changed.append("service_id")
        if decision.urgency is not None and decision.urgency != urgency:
            urgency = decision.urgency
            changed.append("urgency")
        if decision.preferred_date is not None and decision.preferred_date != day:
            day = decision.preferred_date
            changed.append("preferred_date")
        if decision.time_of_day is not None and decision.time_of_day.value != time_of_day:
            time_of_day = decision.time_of_day.value
            changed.append("time_of_day")

    if decision.decision != "reject":
        _check_values(session, service_id, day, clock)
        # Where the AI found nothing, the enquiry keeps what it had.
        if service_id is not None:
            enquiry.preferred_service_id = service_id
        enquiry.urgency = urgency
        if day is not None:
            enquiry.preferred_date = day
        if time_of_day is not None:
            enquiry.preferred_time_of_day = time_of_day

    now = clock.now()
    suggestion.status = OUTCOME[decision.decision].value
    suggestion.decided_at = now
    suggestion.decided_by = decision.staff_id
    session.flush()
    record_audit_event(
        session,
        actor=Actor.staff(decision.staff_id),
        action="enquiry.ai_suggestion_decided",
        entity_type="enquiry",
        entity_id=enquiry.id,
        occurred_at=now,
        details={
            "suggestion_id": suggestion.id,
            "decision": decision.decision,
            "changed_fields": changed,
        },
    )
    return _to_read([enquiry], session)[0]


def _check_values(session: Session, service_id: int | None, day: date | None, clock: Clock) -> None:
    """The same service and date rules as the public form."""
    if service_id is not None and business.get_active_service(session, service_id) is None:
        raise InvalidEnquiry("service_id", "That service isn't offered by this business.")
    if day is not None:
        today = _business_today(session, clock)
        if day < today:
            raise InvalidEnquiry("preferred_date", "Choose today or a later date.")
        if day > today + timedelta(days=MAX_DAYS_AHEAD):
            raise InvalidEnquiry(
                "preferred_date", f"Choose a date within the next {MAX_DAYS_AHEAD} days."
            )
