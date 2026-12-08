"""Audit trail. Every consequential action records an event in the same transaction."""

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from . import repository
from .models import AuditEvent
from .schemas import Actor, AuditEventRead


def record_audit_event(
    session: Session,
    *,
    actor: Actor,
    action: str,
    entity_type: str,
    entity_id: int,
    occurred_at: datetime,
    details: dict[str, Any] | None = None,
) -> AuditEventRead:
    event = AuditEvent(
        occurred_at=occurred_at,
        actor_type=actor.type.value,
        actor_id=actor.id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
    )
    return AuditEventRead.model_validate(repository.insert(session, event))


def list_events_for(session: Session, entity_type: str, entity_id: int) -> list[AuditEventRead]:
    events = repository.events_for(session, entity_type, entity_id)
    return [AuditEventRead.model_validate(e) for e in events]
