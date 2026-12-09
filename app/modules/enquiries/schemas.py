from datetime import date, datetime
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.shared.phone import normalise_phone

from .models import EnquiryChannel, EnquiryStatus, TimeOfDay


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
    received_at: datetime
    status_changed_at: datetime


class HistoryEntry(BaseModel):
    occurred_at: datetime
    action: str
    actor: str
    details: dict[str, Any]


class EnquiryDetail(EnquiryRead):
    """One enquiry in full, for staff: contact details, next statuses and history."""

    customer_email: str | None
    customer_phone: str | None
    allowed_next: list[EnquiryStatus]
    history: list[HistoryEntry]


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: EnquiryStatus
    staff_id: int
