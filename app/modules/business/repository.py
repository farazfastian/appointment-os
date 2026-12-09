"""Data access for Business, Service and StaffMember. Tenant filtering is automatic."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Business, Service, StaffMember


def active_businesses(session: Session) -> list[Business]:
    return list(session.scalars(select(Business).where(Business.is_active).order_by(Business.name)))


def business_by_slug(session: Session, slug: str) -> Business | None:
    return session.scalars(select(Business).where(Business.slug == slug)).first()


def business_by_id(session: Session, business_id: int) -> Business | None:
    return session.get(Business, business_id)


def active_services(session: Session) -> list[Service]:
    return list(session.scalars(select(Service).where(Service.is_active).order_by(Service.name)))


def service_by_id(session: Session, service_id: int) -> Service | None:
    return session.get(Service, service_id)


def service_by_name(session: Session, name: str) -> Service | None:
    return session.scalars(select(Service).where(Service.name == name)).first()


def active_staff(session: Session) -> list[StaffMember]:
    query = select(StaffMember).where(StaffMember.is_active).order_by(StaffMember.display_name)
    return list(session.scalars(query))


def staff_by_name(session: Session, display_name: str) -> StaffMember | None:
    query = select(StaffMember).where(StaffMember.display_name == display_name)
    return session.scalars(query).first()
