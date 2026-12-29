from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict


class ActorType(StrEnum):
    CUSTOMER = "customer"
    STAFF = "staff"
    SYSTEM = "system"


@dataclass(frozen=True)
class Actor:
    """Who did something. Staff identity is self-declared until Phase 6 auth."""

    type: ActorType
    id: int | None = None

    @classmethod
    def customer(cls) -> "Actor":
        return cls(ActorType.CUSTOMER)

    @classmethod
    def staff(cls, staff_id: int) -> "Actor":
        return cls(ActorType.STAFF, staff_id)

    @classmethod
    def system(cls) -> "Actor":
        return cls(ActorType.SYSTEM)


class AuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    occurred_at: datetime
    actor_type: ActorType
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: int
    details: dict[str, Any]


class AIOutcome(StrEnum):
    OK = "ok"
    UNAVAILABLE = "unavailable"
    BAD_RESPONSE = "bad_response"
    INVALID_OUTPUT = "invalid_output"


class AIInteractionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    occurred_at: datetime
    purpose: str
    entity_type: str
    entity_id: int
    model: str
    prompt_name: str
    prompt_version: str
    outcome: AIOutcome
    latency_ms: int
    input_tokens: int | None
    output_tokens: int | None
    error: str | None = None
    tool_calls: int | None = None
