from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, TimestampMixin, UTCDateTime
from app.shared.tenancy import TenantScoped


class EnquiryStatus(StrEnum):
    NEW = "new"
    IN_REVIEW = "in_review"
    AWAITING_CUSTOMER = "awaiting_customer"
    CONTACTED = "contacted"
    CONVERTED = "converted"
    CLOSED = "closed"


# The status workflow from docs/spec/enquiries.md. Anything not listed here is refused.
ALLOWED_TRANSITIONS: dict[EnquiryStatus, frozenset[EnquiryStatus]] = {
    EnquiryStatus.NEW: frozenset({EnquiryStatus.IN_REVIEW, EnquiryStatus.CLOSED}),
    EnquiryStatus.IN_REVIEW: frozenset(
        {EnquiryStatus.AWAITING_CUSTOMER, EnquiryStatus.CONTACTED, EnquiryStatus.CLOSED}
    ),
    EnquiryStatus.AWAITING_CUSTOMER: frozenset(
        {EnquiryStatus.IN_REVIEW, EnquiryStatus.CONTACTED, EnquiryStatus.CLOSED}
    ),
    EnquiryStatus.CONTACTED: frozenset(
        {EnquiryStatus.AWAITING_CUSTOMER, EnquiryStatus.CONVERTED, EnquiryStatus.CLOSED}
    ),
    EnquiryStatus.CONVERTED: frozenset(),
    EnquiryStatus.CLOSED: frozenset({EnquiryStatus.IN_REVIEW}),
}


class EnquiryChannel(StrEnum):
    WEB_FORM = "web_form"
    PHONE = "phone"
    EMAIL = "email"
    WALK_IN = "walk_in"


class TimeOfDay(StrEnum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"
    ANY = "any"


class Enquiry(TenantScoped, TimestampMixin, Base):
    __tablename__ = "enquiry"
    __table_args__ = (
        UniqueConstraint("business_id", "id"),
        # Composite keys: the database itself refuses links across tenants (ADR-0006).
        ForeignKeyConstraint(
            ["business_id", "customer_id"], ["customer.business_id", "customer.id"]
        ),
        ForeignKeyConstraint(
            ["business_id", "preferred_service_id"], ["service.business_id", "service.id"]
        ),
        ForeignKeyConstraint(
            ["business_id", "assigned_staff_id"], ["staff_member.business_id", "staff_member.id"]
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(Integer)
    channel: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)
    preferred_service_id: Mapped[int | None] = mapped_column(Integer)
    preferred_date: Mapped[date | None] = mapped_column(Date)
    preferred_time_of_day: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(30), default=EnquiryStatus.NEW.value, index=True)
    assigned_staff_id: Mapped[int | None] = mapped_column(Integer)
    urgency: Mapped[str | None] = mapped_column(String(20))  # set only by a staff decision
    received_at: Mapped[datetime] = mapped_column(UTCDateTime())
    status_changed_at: Mapped[datetime] = mapped_column(UTCDateTime())


class SuggestionStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    EDITED = "edited"
    REJECTED = "rejected"


class EnquirySuggestion(TenantScoped, Base):
    """Fields the AI proposed for an enquiry. A proposal only: never copied onto the enquiry
    without a staff decision (ADR-0004, US-16)."""

    __tablename__ = "enquiry_suggestion"
    __table_args__ = (
        ForeignKeyConstraint(["business_id", "enquiry_id"], ["enquiry.business_id", "enquiry.id"]),
        ForeignKeyConstraint(["business_id", "service_id"], ["service.business_id", "service.id"]),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    enquiry_id: Mapped[int] = mapped_column(Integer, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    status: Mapped[str] = mapped_column(String(20), default=SuggestionStatus.PROPOSED.value)
    service_id: Mapped[int | None] = mapped_column(Integer)
    urgency: Mapped[str] = mapped_column(String(20))
    preferred_date: Mapped[date | None] = mapped_column(Date)
    time_of_day: Mapped[str | None] = mapped_column(String(20))
    summary: Mapped[str] = mapped_column(Text)
    injection_suspected: Mapped[bool] = mapped_column(Boolean)
    model: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(20))
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    decided_by: Mapped[int | None] = mapped_column(Integer)
