"""Idempotent loader for the synthetic sample data in data/. Safe to run more than once."""

import json
from datetime import timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.modules import booking
from app.modules.business.models import Business, Service, StaffMember
from app.modules.enquiries import (
    EnquiryChannel,
    EnquiryCreate,
    count_enquiries,
    create_enquiry,
)
from app.modules.governance import Actor
from app.shared.clock import Clock, FixedClock
from app.shared.tenancy import set_tenant

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load(name: str) -> Any:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def seed_all(factory: sessionmaker[Session], clock: Clock) -> None:
    businesses = _load("sample_businesses.json")
    enquiries = _load("sample_enquiries.json")
    for spec in businesses:
        business_id = _upsert_business(factory, spec)
        with factory() as session:
            set_tenant(session, business_id)
            _upsert_catalogue(session, spec)
            if count_enquiries(session) == 0:
                _seed_enquiries(session, enquiries.get(spec["slug"], []), clock)
            if not booking.has_slots(session):
                today = clock.now().astimezone(ZoneInfo(spec["timezone"])).date()
                booking.generate_slots(session, start=today)
            session.commit()


def _upsert_business(factory: sessionmaker[Session], spec: dict[str, Any]) -> int:
    with factory() as session:
        business = session.scalars(select(Business).where(Business.slug == spec["slug"])).first()
        if business is None:
            business = Business(slug=spec["slug"])
            session.add(business)
        business.name = spec["name"]
        business.vertical = spec["vertical"]
        business.timezone = spec["timezone"]
        business.opening_hours = spec["opening_hours"]
        business.default_buffer_minutes = spec["default_buffer_minutes"]
        business.is_active = True
        session.commit()
        return business.id


def _upsert_catalogue(session: Session, spec: dict[str, Any]) -> None:
    for item in spec["services"]:
        service = session.scalars(select(Service).where(Service.name == item["name"])).first()
        if service is None:
            service = Service(name=item["name"])
            session.add(service)
        service.duration_minutes = item["duration_minutes"]
        service.price_pkr = item.get("price_pkr")
        service.requires_staff_review = item.get("requires_staff_review", False)
        service.is_active = True
    for item in spec["staff"]:
        query = select(StaffMember).where(StaffMember.display_name == item["display_name"])
        staff = session.scalars(query).first()
        if staff is None:
            staff = StaffMember(display_name=item["display_name"])
            session.add(staff)
        staff.role = item["role"]
        staff.job_title = item["job_title"]
        staff.is_active = True
    session.flush()


def _seed_enquiries(session: Session, rows: list[dict[str, Any]], clock: Clock) -> None:
    services = {s.name: s.id for s in session.scalars(select(Service))}
    for row in rows:
        data = EnquiryCreate(
            full_name=row["full_name"],
            email=row.get("email"),
            phone=row.get("phone"),
            message=row["message"],
            preferred_service_id=services.get(row["preferred_service"] or ""),
            preferred_time_of_day=row.get("preferred_time_of_day"),
        )
        received = FixedClock(clock.now() - timedelta(minutes=row["received_minutes_ago"]))
        create_enquiry(
            session, data, channel=EnquiryChannel.WEB_FORM, actor=Actor.system(), clock=received
        )
