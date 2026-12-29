"""Governance module: the append-only audit trail and the LLM call log. Public interface below."""

from .ai import LoggedLLMClient, call_llm, list_ai_interactions_for
from .schemas import Actor, ActorType, AIInteractionRead, AIOutcome, AuditEventRead
from .service import list_events_for, record_audit_event

__all__ = [
    "AIInteractionRead",
    "AIOutcome",
    "Actor",
    "ActorType",
    "AuditEventRead",
    "LoggedLLMClient",
    "call_llm",
    "list_ai_interactions_for",
    "list_events_for",
    "record_audit_event",
]
