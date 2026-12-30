from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import Tenant, get_clock, get_db, get_llm_client, get_tenant
from app.modules.booking import AIProposalFailed, AppointmentRead, SlotProposalResult
from app.modules.governance import Actor
from app.shared.clock import Clock
from app.shared.llm import LLMClient

from . import service, suggestions
from .models import EnquiryChannel, EnquiryStatus
from .schemas import (
    BookingRequest,
    EnquiryCreate,
    EnquiryDetail,
    EnquiryRead,
    ProposeSlotRequest,
    StatusChange,
    SuggestionDecision,
    SuggestionRead,
    SuggestRequest,
)

router = APIRouter(prefix="/api/v1/enquiries", tags=["enquiries"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentTenant = Annotated[Tenant, Depends(get_tenant)]
CurrentClock = Annotated[Clock, Depends(get_clock)]


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_enquiry(
    data: EnquiryCreate, db: DbSession, _tenant: CurrentTenant, clock: CurrentClock
) -> EnquiryRead:
    """Public form submission: always channel web_form, actor customer."""
    created = service.create_enquiry(
        db, data, channel=EnquiryChannel.WEB_FORM, actor=Actor.customer(), clock=clock
    )
    db.commit()
    return created


@router.get("")
def list_enquiries(
    db: DbSession,
    _tenant: CurrentTenant,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[EnquiryRead]:
    return service.list_enquiries(db, limit=limit, offset=offset)


@router.get("/status-counts")
def status_counts(db: DbSession, _tenant: CurrentTenant) -> dict[EnquiryStatus, int]:
    return service.status_counts(db)


@router.get("/{enquiry_id}")
def get_enquiry(enquiry_id: int, db: DbSession, _tenant: CurrentTenant) -> EnquiryDetail:
    return service.get_enquiry_detail(db, enquiry_id)


@router.post("/{enquiry_id}/status")
def change_status(
    enquiry_id: int,
    change: StatusChange,
    db: DbSession,
    _tenant: CurrentTenant,
    clock: CurrentClock,
) -> EnquiryRead:
    """Staff move an enquiry to an allowed next status (SPEC workflow)."""
    updated = service.change_status(db, enquiry_id, change, clock=clock)
    db.commit()
    return updated


@router.post("/{enquiry_id}/suggestion", status_code=status.HTTP_201_CREATED)
def suggest_fields(
    enquiry_id: int,
    request: SuggestRequest,
    db: DbSession,
    _tenant: CurrentTenant,
    clock: CurrentClock,
    llm: Annotated[LLMClient, Depends(get_llm_client)],
) -> SuggestionRead:
    """Staff ask the AI to suggest fields. Stored as a proposal; the enquiry is not changed."""
    try:
        suggestion = suggestions.suggest_fields(
            db, enquiry_id, staff_id=request.staff_id, client=llm, clock=clock
        )
    except suggestions.AISuggestionFailed:
        db.commit()  # keep the AI call log even when the call failed
        raise
    db.commit()
    return suggestion


@router.post("/{enquiry_id}/suggestion/{suggestion_id}/decision")
def decide_suggestion(
    enquiry_id: int,
    suggestion_id: int,
    decision: SuggestionDecision,
    db: DbSession,
    _tenant: CurrentTenant,
    clock: CurrentClock,
) -> EnquiryRead:
    """Staff accept, edit or reject an AI suggestion. Only this changes the enquiry (US-16)."""
    updated = suggestions.decide_suggestion(db, enquiry_id, suggestion_id, decision, clock=clock)
    db.commit()
    return updated


@router.post("/{enquiry_id}/booking", status_code=status.HTTP_201_CREATED)
def book_enquiry(
    enquiry_id: int,
    request: BookingRequest,
    db: DbSession,
    _tenant: CurrentTenant,
    clock: CurrentClock,
) -> AppointmentRead:
    """Staff book a free slot for an enquiry; the enquiry becomes converted (US-17)."""
    appointment = service.book_enquiry(db, enquiry_id, request, clock=clock)
    db.commit()
    return appointment


@router.post("/{enquiry_id}/slot-proposal")
def propose_slot(
    enquiry_id: int,
    request: ProposeSlotRequest,
    response: Response,
    db: DbSession,
    _tenant: CurrentTenant,
    clock: CurrentClock,
    llm: Annotated[LLMClient, Depends(get_llm_client)],
) -> SlotProposalResult:
    """Staff ask the AI to propose one slot (US-19): 201 with a stored proposal, or 200 saying
    it was routed to staff or no valid slot was found. Nothing is booked."""
    try:
        result = service.propose_slot(
            db, enquiry_id, staff_id=request.staff_id, client=llm, clock=clock
        )
    except AIProposalFailed:
        db.commit()  # keep the AI call log even when the attempt failed
        raise
    db.commit()
    response.status_code = (
        status.HTTP_201_CREATED if result.outcome == "proposed" else status.HTTP_200_OK
    )
    return result
