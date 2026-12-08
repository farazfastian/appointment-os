from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Boolean, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, TimestampMixin
from app.shared.tenancy import TenantScoped


class StaffRole(StrEnum):
    PRACTITIONER = "practitioner"
    FRONT_DESK = "front_desk"
    OWNER = "owner"


class Business(TimestampMixin, Base):
    """The tenant. The only table without business_id."""

    __tablename__ = "business"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    vertical: Mapped[str] = mapped_column(String(50))
    timezone: Mapped[str] = mapped_column(String(50))
    opening_hours: Mapped[dict[str, Any]] = mapped_column(JSON)
    default_buffer_minutes: Mapped[int] = mapped_column(Integer, default=15)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Service(TenantScoped, TimestampMixin, Base):
    __tablename__ = "service"
    __table_args__ = (
        UniqueConstraint("business_id", "name"),
        UniqueConstraint("business_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    duration_minutes: Mapped[int] = mapped_column(Integer)
    price_pkr: Mapped[int | None] = mapped_column(Integer)
    requires_staff_review: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class StaffMember(TenantScoped, TimestampMixin, Base):
    __tablename__ = "staff_member"
    __table_args__ = (
        UniqueConstraint("business_id", "display_name"),
        UniqueConstraint("business_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))
    job_title: Mapped[str] = mapped_column(String(60))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
