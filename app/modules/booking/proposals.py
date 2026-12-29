"""US-19: ask the AI to propose a slot for an enquiry and store it as a proposal.

The proposal is never booked here; staff approve, change or reject it in US-20 (ADR-0004).
"""

from collections.abc import Sequence
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.modules import business
from app.modules.governance import LoggedLLMClient
from app.shared.clock import Clock
from app.shared.errors import DomainError
from app.shared.llm import LLMBadResponse, LLMClient, LLMError, load_prompt

from . import repository
from .models import SlotProposal
from .proposer import (
    SLOT_PROMPT_NAME,
    SLOT_PROMPT_VERSION,
    ProposalContext,
    ProposalService,
    propose_with_tools,
)
from .schemas import SlotProposalRead, SlotProposalResult
from .service import find_free_slots


class AIProposalFailed(DomainError):
    status_code = 502
    code = "ai_unavailable"


def propose_slot(
    session: Session,
    *,
    enquiry_id: int,
    message: str,
    received_at: datetime,
    known_service_id: int | None,
    known_urgency: str | None,
    client: LLMClient,
    clock: Clock,
) -> SlotProposalResult:
    """Run the gate and the tool loop for one enquiry of the current business.

    Raises AIProposalFailed when the model is down or misbehaves. Every model call is logged
    either way, so the caller should commit before re-raising.
    """
    biz = business.current_business(session)
    services = business.list_services(session)
    by_name = {s.name: s for s in services}
    by_id = {s.id: s for s in services}
    known = by_id.get(known_service_id) if known_service_id is not None else None
    ctx = ProposalContext(
        business_name=biz.name,
        timezone=biz.timezone,
        services=tuple(ProposalService(s.name, s.requires_staff_review) for s in services),
        received_at=received_at,
        known_service=known.name if known else None,
        known_urgency=known_urgency,
    )

    def find_day(service: str, on: date, time_of_day: str | None) -> Sequence[tuple[str, datetime]]:
        # The tool runs in this request's tenant session: the model can't name a business.
        slots = find_free_slots(
            session, service_id=by_name[service].id, on=on, time_of_day=time_of_day, clock=clock
        )
        return [(s.staff_name, s.starts_at) for s in slots]

    prompt = load_prompt(SLOT_PROMPT_NAME, SLOT_PROMPT_VERSION)
    logged = LoggedLLMClient(
        session,
        client,
        prompt=prompt,
        purpose="slot_proposal",
        entity_type="enquiry",
        entity_id=enquiry_id,
        clock=clock,
    )
    try:
        answer = propose_with_tools(logged, prompt, ctx, message, find_day)
        logged.finish()
    except LLMBadResponse as error:
        logged.finish(error)
        raise AIProposalFailed(_failed_message(error.detail)) from None
    except LLMError as error:
        raise AIProposalFailed(_failed_message(error.detail)) from None

    if answer.outcome != "proposed":
        return SlotProposalResult(outcome=answer.outcome)
    assert answer.service is not None and answer.starts_at is not None
    service = by_name[answer.service]
    local_day = answer.starts_at.date()
    # Re-check against the database: the slot must still be free for that practitioner.
    still_free = [
        s
        for s in find_free_slots(
            session, service_id=service.id, on=local_day, time_of_day=None, clock=clock
        )
        if s.staff_name == answer.practitioner and s.starts_at == answer.starts_at
    ]
    if not still_free:
        return SlotProposalResult(outcome="no_valid_proposal")
    slot = still_free[0]
    proposal = repository.insert_proposal(
        session,
        SlotProposal(
            enquiry_id=enquiry_id,
            service_id=service.id,
            staff_id=slot.staff_id,
            starts_at=slot.starts_at,
            status="proposed",
            injection_suspected=answer.injection_suspected,
            model=logged.model,
            prompt_version=prompt.version,
            created_at=clock.now(),
        ),
    )
    return SlotProposalResult(outcome="proposed", proposal=_to_read(session, proposal))


def latest_proposal_for_enquiry(session: Session, enquiry_id: int) -> SlotProposalRead | None:
    proposal = repository.latest_proposal_for_enquiry(session, enquiry_id)
    return _to_read(session, proposal) if proposal else None


def _to_read(session: Session, proposal: SlotProposal) -> SlotProposalRead:
    services = {s.id: s for s in business.list_services(session)}
    staff = {s.id: s.display_name for s in business.list_staff(session)}
    service = services[proposal.service_id]
    return SlotProposalRead(
        id=proposal.id,
        enquiry_id=proposal.enquiry_id,
        status=proposal.status,
        service_id=service.id,
        service_name=service.name,
        staff_id=proposal.staff_id,
        staff_name=staff.get(proposal.staff_id, f"Staff #{proposal.staff_id}"),
        starts_at=proposal.starts_at,
        ends_at=proposal.starts_at + timedelta(minutes=service.duration_minutes),
        injection_suspected=proposal.injection_suspected,
        model=proposal.model,
        prompt_version=proposal.prompt_version,
        created_at=proposal.created_at,
    )


def _failed_message(detail: str) -> str:
    """A short reason staff can act on or pass to the builder. Never text or keys."""
    reason = detail or "unknown"
    return f"The AI couldn't propose a slot ({reason}). Try again, or pick a slot yourself."
