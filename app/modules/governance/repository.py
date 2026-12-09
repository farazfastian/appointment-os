"""Append-only access to audit events: insert and read, never update or delete."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuditEvent


def insert(session: Session, event: AuditEvent) -> AuditEvent:
    session.add(event)
    session.flush()
    return event


def events_for(session: Session, entity_type: str, entity_id: int) -> list[AuditEvent]:
    query = (
        select(AuditEvent)
        .where(AuditEvent.entity_type == entity_type, AuditEvent.entity_id == entity_id)
        .order_by(AuditEvent.occurred_at, AuditEvent.id)
    )
    return list(session.scalars(query))
