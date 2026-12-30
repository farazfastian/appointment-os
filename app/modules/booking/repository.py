"""Data access for slots and appointments. Tenant filtering is automatic."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Appointment, Slot, SlotProposal


def any_slot(session: Session) -> bool:
    return session.scalars(select(Slot.id).limit(1)).first() is not None


def slots_between(
    session: Session, start: datetime, end: datetime, *, staff_id: int | None = None
) -> list[Slot]:
    query = select(Slot).where(Slot.starts_at >= start, Slot.starts_at < end)
    if staff_id is not None:
        query = query.where(Slot.staff_id == staff_id)
    return list(session.scalars(query.order_by(Slot.staff_id, Slot.starts_at)))


def add_slots(session: Session, slots: list[Slot]) -> None:
    session.add_all(slots)
    session.flush()


def insert_appointment(session: Session, appointment: Appointment) -> Appointment:
    session.add(appointment)
    session.flush()
    return appointment


def appointment_for_enquiry(session: Session, enquiry_id: int) -> Appointment | None:
    query = select(Appointment).where(Appointment.enquiry_id == enquiry_id)
    return session.scalars(query.order_by(Appointment.id.desc())).first()


def insert_proposal(session: Session, proposal: SlotProposal) -> SlotProposal:
    session.add(proposal)
    session.flush()
    return proposal


def latest_proposal_for_enquiry(session: Session, enquiry_id: int) -> SlotProposal | None:
    query = select(SlotProposal).where(SlotProposal.enquiry_id == enquiry_id)
    return session.scalars(query.order_by(SlotProposal.id.desc())).first()
