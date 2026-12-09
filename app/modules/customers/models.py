from sqlalchemy import Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, TimestampMixin
from app.shared.tenancy import TenantScoped


class Customer(TenantScoped, TimestampMixin, Base):
    __tablename__ = "customer"
    __table_args__ = (
        UniqueConstraint("business_id", "id"),
        Index("ix_customer_business_email", "business_id", "email"),
        Index("ix_customer_business_phone", "business_id", "phone"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(20))
