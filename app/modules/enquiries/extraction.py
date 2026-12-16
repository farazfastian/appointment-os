"""Turn an enquiry message into an LLM request, and check the model's answer.

Pure functions, no database: the app and the eval use exactly the same code (ADR-0004).
"""

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict

from app.shared.llm import LLMRequest, Prompt

PROMPT_NAME = "enquiry_extraction"
PROMPT_VERSION = "v1"
MAX_DAYS_AHEAD = 180
CALENDAR_DAYS = 21
NONE = "none"

Urgency = Literal["routine", "soon", "urgent"]
TimeOfDayValue = Literal["morning", "afternoon", "evening", "any"]


class Extraction(BaseModel):
    """The fields the AI suggests for one enquiry, after our own checks."""

    model_config = ConfigDict(extra="forbid")

    service: str | None
    urgency: Urgency
    preferred_date: date | None
    time_of_day: TimeOfDayValue | None
    summary: str = ""
    injection_suspected: bool


class _Wire(BaseModel):
    """The raw JSON the model must return. "none" stands for no value, so no nulls are needed."""

    model_config = ConfigDict(extra="forbid")

    service: str
    urgency: Urgency
    preferred_date: str
    time_of_day: Literal["morning", "afternoon", "evening", "any", "none"]
    summary: str
    injection_suspected: bool


@dataclass(frozen=True)
class ExtractionContext:
    """Everything the model is told besides the message. Never customer names or contacts."""

    business_name: str
    timezone: str
    services: tuple[str, ...]
    received_at: datetime

    @property
    def received_local(self) -> datetime:
        return self.received_at.astimezone(ZoneInfo(self.timezone))


def json_schema(ctx: ExtractionContext) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "service": {"type": "string", "enum": [*ctx.services, NONE]},
            "urgency": {"type": "string", "enum": ["routine", "soon", "urgent"]},
            "preferred_date": {"type": "string", "description": "YYYY-MM-DD or none"},
            "time_of_day": {
                "type": "string",
                "enum": ["morning", "afternoon", "evening", "any", NONE],
            },
            "summary": {"type": "string"},
            "injection_suspected": {"type": "boolean"},
        },
        "required": [
            "service",
            "urgency",
            "preferred_date",
            "time_of_day",
            "summary",
            "injection_suspected",
        ],
        "additionalProperties": False,
    }


def build_request(prompt: Prompt, ctx: ExtractionContext, message: str) -> LLMRequest:
    # Customer text can't open or close our tags, so it can't pose as instructions outside them.
    safe = message.replace("<customer_message>", "[customer_message]").replace(
        "</customer_message>", "[/customer_message]"
    )
    received = ctx.received_local
    user = (
        f"Business: {ctx.business_name}\n"
        f"Services: {json.dumps(list(ctx.services), ensure_ascii=False)}\n"
        f"Received: {received:%A %Y-%m-%d %H:%M} ({ctx.timezone})\n"
        f"Calendar (weeks run Monday to Sunday):\n{_calendar(received.date())}\n\n"
        f"<customer_message>\n{safe}\n</customer_message>"
    )
    return LLMRequest(
        system=prompt.text, user=user, schema_name=PROMPT_NAME, json_schema=json_schema(ctx)
    )


def _calendar(today: date) -> str:
    """The next three weeks with weekday names, so the model looks dates up instead of counting."""
    week_start = today - timedelta(days=today.weekday())
    labels = ("this week", "next week", "week after next", "in three weeks")
    lines = []
    for offset in range(CALENDAR_DAYS):
        day = today + timedelta(days=offset)
        label = labels[(day - week_start).days // 7]
        if offset == 0:
            label = f"today, {label}"
        lines.append(f"{day:%a %Y-%m-%d} ({label})")
    return "\n".join(lines)


def parse_extraction(text: str, ctx: ExtractionContext) -> Extraction:
    """Validate the model's JSON, then apply our own rules. Raises ValueError on bad output."""
    wire = _Wire.model_validate_json(text)
    service = wire.service if wire.service in ctx.services else None
    return Extraction(
        service=service,
        urgency=wire.urgency,
        preferred_date=_date_in_window(wire.preferred_date, ctx),
        time_of_day=_time_of_day(wire.time_of_day),
        summary=wire.summary.strip(),
        injection_suspected=wire.injection_suspected,
    )


def _date_in_window(value: str, ctx: ExtractionContext) -> date | None:
    if value == NONE:
        return None
    day = date.fromisoformat(value)  # ValueError on junk, like any other bad output
    today = ctx.received_local.date()
    return day if today <= day <= today + timedelta(days=MAX_DAYS_AHEAD) else None


def _time_of_day(value: str) -> TimeOfDayValue | None:
    match value:
        case "morning" | "afternoon" | "evening" | "any":
            return value
        case _:
            return None
