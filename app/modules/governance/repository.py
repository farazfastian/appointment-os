"""Append-only access to audit events: insert and read, never update or delete."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AIInteraction, AuditEvent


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


def insert_ai_interaction(session: Session, row: AIInteraction) -> AIInteraction:
    session.add(row)
    session.flush()
    return row


def ai_interactions_for(session: Session, entity_type: str, entity_id: int) -> list[AIInteraction]:
    query = (
        select(AIInteraction)
        .where(AIInteraction.entity_type == entity_type, AIInteraction.entity_id == entity_id)
        .order_by(AIInteraction.occurred_at, AIInteraction.id)
    )
    return list(session.scalars(query))
