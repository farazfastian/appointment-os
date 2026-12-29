from datetime import datetime

from sqlalchemy import Boolean, ForeignKeyConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, TimestampMixin, UTCDateTime
from app.shared.tenancy import TenantScoped


class Appointment(TenantScoped, TimestampMixin, Base):
    """A booked visit: one customer, one service, one practitioner, a start and an end."""

    __tablename__ = "appointment"
    __table_args__ = (
        UniqueConstraint("business_id", "id"),
        # Composite keys: the database itself refuses links across tenants (ADR-0006).
        ForeignKeyConstraint(
            ["business_id", "customer_id"], ["customer.business_id", "customer.id"]
        ),
        ForeignKeyConstraint(["business_id", "service_id"], ["service.business_id", "service.id"]),
        ForeignKeyConstraint(
            ["business_id", "staff_id"], ["staff_member.business_id", "staff_member.id"]
        ),
        ForeignKeyConstraint(["business_id", "enquiry_id"], ["enquiry.business_id", "enquiry.id"]),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    enquiry_id: Mapped[int] = mapped_column(Integer, index=True)
    customer_id: Mapped[int] = mapped_column(Integer)
    service_id: Mapped[int] = mapped_column(Integer)
    staff_id: Mapped[int] = mapped_column(Integer)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime())
    ends_at: Mapped[datetime] = mapped_column(UTCDateTime())
    status: Mapped[str] = mapped_column(String(20), default="booked")


class Slot(TenantScoped, Base):
    """A 30-minute block of one practitioner's time. Free while appointment_id is null."""

    __tablename__ = "slot"
    __table_args__ = (
        UniqueConstraint("business_id", "staff_id", "starts_at"),
        ForeignKeyConstraint(
            ["business_id", "staff_id"], ["staff_member.business_id", "staff_member.id"]
        ),
        ForeignKeyConstraint(
            ["business_id", "appointment_id"], ["appointment.business_id", "appointment.id"]
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int] = mapped_column(Integer, index=True)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    ends_at: Mapped[datetime] = mapped_column(UTCDateTime())
    appointment_id: Mapped[int | None] = mapped_column(Integer)


class SlotProposal(TenantScoped, Base):
    """One slot the AI proposed for an enquiry (US-19). Booking it needs staff (US-20)."""

    __tablename__ = "slot_proposal"
    __table_args__ = (
        UniqueConstraint("business_id", "id"),
        ForeignKeyConstraint(["business_id", "enquiry_id"], ["enquiry.business_id", "enquiry.id"]),
        ForeignKeyConstraint(["business_id", "service_id"], ["service.business_id", "service.id"]),
        ForeignKeyConstraint(
            ["business_id", "staff_id"], ["staff_member.business_id", "staff_member.id"]
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    enquiry_id: Mapped[int] = mapped_column(Integer, index=True)
    service_id: Mapped[int] = mapped_column(Integer)
    staff_id: Mapped[int] = mapped_column(Integer)  # the practitioner
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime())
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    injection_suspected: Mapped[bool] = mapped_column(Boolean, default=False)
    model: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
