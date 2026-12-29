from datetime import date, datetime
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.modules.booking import AppointmentRead, SlotProposalRead
from app.shared.phone import normalise_phone

from .models import EnquiryChannel, EnquiryStatus, SuggestionStatus, TimeOfDay


class EnquiryCreate(BaseModel):
    """What a customer submits. The channel and tenant never come from the body."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=25)
    message: str = Field(min_length=10, max_length=2000)
    preferred_service_id: int | None = None
    preferred_date: date | None = None
    preferred_time_of_day: TimeOfDay | None = None

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        return normalise_phone(value) if value else None

    @model_validator(mode="after")
    def require_contact(self) -> Self:
        if not self.email and not self.phone:
            raise ValueError("Give an email address or a phone number so we can reply.")
        return self


class EnquiryRead(BaseModel):
    id: int
    reference: str
    customer_id: int
    customer_name: str
    channel: EnquiryChannel
    message: str
    preferred_service_id: int | None
    preferred_service_name: str | None
    preferred_date: date | None
    preferred_time_of_day: TimeOfDay | None
    status: EnquiryStatus
    urgency: str | None = None
    received_at: datetime
    status_changed_at: datetime


class HistoryEntry(BaseModel):
    occurred_at: datetime
    action: str
    actor: str
    details: dict[str, Any]


class SuggestionRead(BaseModel):
    """The latest AI suggestion for an enquiry: a proposal for staff to check."""

    id: int
    status: SuggestionStatus
    service_id: int | None
    service_name: str | None
    urgency: str
    preferred_date: date | None
    time_of_day: str | None
    summary: str
    injection_suspected: bool
    model: str
    prompt_version: str
    created_at: datetime


class AICallRead(BaseModel):
    """One LLM call made for this enquiry, as staff see it: outcome only, no text."""

    outcome: str
    prompt_version: str


class SuggestionDecision(BaseModel):
    """Staff's decision on a suggestion. For `edit`, any field given replaces the AI's value."""

    model_config = ConfigDict(extra="forbid")

    staff_id: int
    decision: Literal["accept", "edit", "reject"]
    service_id: int | None = None
    urgency: Literal["routine", "soon", "urgent"] | None = None
    preferred_date: date | None = None
    time_of_day: TimeOfDay | None = None


class SuggestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    staff_id: int


class ProposeSlotRequest(BaseModel):
    """Staff ask the AI to propose a slot (US-19)."""

    model_config = ConfigDict(extra="forbid")

    staff_id: int


class EnquiryDetail(EnquiryRead):
    """One enquiry in full, for staff: contact details, next statuses, history and AI help."""

    customer_email: str | None
    customer_phone: str | None
    allowed_next: list[EnquiryStatus]
    history: list[HistoryEntry]
    suggestion: SuggestionRead | None = None
    ai_calls: list[AICallRead] = []
    appointment: AppointmentRead | None = None
    slot_proposal: SlotProposalRead | None = None


class BookingRequest(BaseModel):
    """Staff book an enquiry into a free slot (US-17)."""

    model_config = ConfigDict(extra="forbid")

    staff_id: int  # who is booking
    practitioner_id: int  # whose time is booked
    service_id: int
    starts_at: datetime

    @field_validator("starts_at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Give the start time with its timezone.")
        return value


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: EnquiryStatus
    staff_id: int
