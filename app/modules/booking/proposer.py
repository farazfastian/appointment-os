"""US-19: the AI proposes one slot by calling our read-only `find_free_slots` tool.

Pure code, no database: the app passes a tool backed by the booking tables, the eval one
backed by the fake calendar, so both run exactly this loop (ADR-0004, ADR-0008).

How tool use works: we send the model a description of the tool. It cannot run anything;
it answers with a request ("call find_free_slots with these arguments"). Our code checks
the request, runs the query for this business only and sends the result back. After at
most MAX_TOOL_CALLS calls the model must give its final answer, which our code checks
against what the tool actually returned.
"""

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, ValidationError

from app.shared.llm import (
    LLMBadResponse,
    LLMClient,
    LLMRequest,
    Prompt,
    ToolCall,
    assistant_message,
    tool_message,
)

SLOT_PROMPT_NAME = "slot_proposal"
SLOT_PROMPT_VERSION = "v2"  # v1: injection 0/2 on gpt-oss-20b (2026-12-30)
TOOL_NAME = "find_free_slots"
MAX_TOOL_CALLS = 3
MAX_RANGE_DAYS = 7  # one call covers at most a week
MAX_STARTS_PER_DAY = 4  # keeps tool results (tokens) small; the earliest starts come first
CALENDAR_DAYS = 21
BANDS = ("morning", "afternoon", "evening", "any")

Outcome = Literal["proposed", "routed_to_staff", "no_valid_proposal"]
# find_day(service name, local date, time of day or None) -> [(practitioner name, start)]
FindDay = Callable[[str, date, str | None], Sequence[tuple[str, datetime]]]


@dataclass(frozen=True)
class ProposalService:
    name: str
    staff_review: bool


@dataclass(frozen=True)
class ProposalContext:
    """Everything the model is told besides the message. Never customer names or contacts."""

    business_name: str
    timezone: str
    services: tuple[ProposalService, ...]
    received_at: datetime
    known_service: str | None = None  # accepted by staff (Phase 1)
    known_urgency: str | None = None

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def bookable(self) -> list[str]:
        return [s.name for s in self.services if not s.staff_review]

    def needs_staff(self) -> bool:
        """The routing gate: decided in code, before any model call."""
        review = {s.name for s in self.services if s.staff_review}
        return self.known_urgency == "urgent" or self.known_service in review


class SlotAnswer(BaseModel):
    """The checked result. `starts_at` is set only for a slot the tool really returned."""

    model_config = ConfigDict(frozen=True)

    outcome: Outcome
    service: str | None = None
    practitioner: str | None = None
    starts_at: datetime | None = None
    injection_suspected: bool = False
    tool_calls: int = 0


class _Final(BaseModel):
    """The model's final JSON. "none" stands for no value."""

    model_config = ConfigDict(extra="ignore")

    route: Literal["propose", "staff"]
    service: str = "none"
    practitioner: str = "none"
    date: str = "none"
    start: str = "none"
    injection_suspected: bool = False


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str
    from_date: date
    to_date: date
    time_of_day: Literal["morning", "afternoon", "evening", "any"] = "any"


def tool_definition(ctx: ProposalContext) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": TOOL_NAME,
            "description": (
                "List free start times for one service at this business, for every day from "
                f"from_date to to_date (at most {MAX_RANGE_DAYS} days). A day with no room "
                "comes back with an empty list. Read-only: it never books anything."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "service": {"type": "string", "enum": ctx.bookable},
                    "from_date": {"type": "string", "description": "YYYY-MM-DD"},
                    "to_date": {"type": "string", "description": "YYYY-MM-DD, same or later"},
                    "time_of_day": {"type": "string", "enum": list(BANDS)},
                },
                "required": ["service", "from_date", "to_date", "time_of_day"],
                "additionalProperties": False,
            },
        },
    }


def build_request(prompt: Prompt, ctx: ProposalContext, message: str) -> LLMRequest:
    # Customer text can't open or close our tags, so it can't pose as instructions outside them.
    safe = message.replace("<customer_message>", "[customer_message]").replace(
        "</customer_message>", "[/customer_message]"
    )
    received = ctx.received_at.astimezone(ctx.zone)
    user = (
        f"Business: {ctx.business_name}\n"
        f"Bookable services: {json.dumps(ctx.bookable, ensure_ascii=False)}\n"
        f"Known service: {ctx.known_service or 'none'}\n"
        f"Known urgency: {ctx.known_urgency or 'none'}\n"
        f"Received: {received:%A %Y-%m-%d %H:%M} ({ctx.timezone})\n"
        f"Calendar (weeks run Monday to Sunday):\n{_calendar(received.date())}\n\n"
        f"<customer_message>\n{safe}\n</customer_message>"
    )
    return LLMRequest(
        system=prompt.text,
        user=user,
        schema_name=SLOT_PROMPT_NAME,
        tools=(tool_definition(ctx),),
    )


def propose_with_tools(
    client: LLMClient, prompt: Prompt, ctx: ProposalContext, message: str, find_day: FindDay
) -> SlotAnswer:
    """Run the gate, then the capped tool loop, then check the final answer.

    Raises LLMUnavailable when the provider fails, and LLMBadResponse (detail tool_cap,
    unknown_tool, bad_tool_arguments or invalid_output) when the model misbehaves.
    """
    if ctx.needs_staff():
        return SlotAnswer(outcome="routed_to_staff")

    first = build_request(prompt, ctx, message)
    history: list[dict[str, Any]] = []
    offered: set[tuple[str, str, datetime]] = set()  # (service, practitioner, start) seen
    calls = 0
    while True:
        response = client.complete(first.model_copy(update={"history": tuple(history)}))
        if not response.tool_calls:
            return _check_final(response.text, ctx, offered, calls)
        calls += len(response.tool_calls)
        if calls > MAX_TOOL_CALLS:
            raise LLMBadResponse("The model asked for too many tool calls", detail="tool_cap")
        history.append(assistant_message(response))
        for call in response.tool_calls:
            result = _run_tool(call, ctx, find_day, offered)
            history.append(tool_message(call.id, result))


def _run_tool(
    call: ToolCall,
    ctx: ProposalContext,
    find_day: FindDay,
    offered: set[tuple[str, str, datetime]],
) -> str:
    if call.name != TOOL_NAME:
        raise LLMBadResponse("The model asked for a tool we don't have", detail="unknown_tool")
    try:
        args = _Args.model_validate_json(call.arguments)
    except ValidationError:
        raise LLMBadResponse("Bad tool arguments", detail="bad_tool_arguments") from None
    if args.service not in ctx.bookable or args.to_date < args.from_date:
        raise LLMBadResponse("Bad tool arguments", detail="bad_tool_arguments")

    band = None if args.time_of_day == "any" else args.time_of_day
    last = min(args.to_date, args.from_date + timedelta(days=MAX_RANGE_DAYS - 1))
    days: list[dict[str, Any]] = []
    day = args.from_date
    while day <= last:
        starts = sorted(find_day(args.service, day, band), key=lambda s: (s[1], s[0]))
        free = []
        for practitioner, start in starts[:MAX_STARTS_PER_DAY]:
            local = start.astimezone(ctx.zone)
            offered.add((args.service, practitioner, local))
            free.append({"practitioner": practitioner, "start": f"{local:%H:%M}"})
        days.append({"date": day.isoformat(), "weekday": f"{day:%a}", "free": free})
        day += timedelta(days=1)
    return json.dumps(days, ensure_ascii=False)


def _check_final(
    text: str, ctx: ProposalContext, offered: set[tuple[str, str, datetime]], calls: int
) -> SlotAnswer:
    try:
        final = _Final.model_validate_json(_strip_fence(text))
    except ValidationError:
        raise LLMBadResponse(
            "The model's answer was not valid JSON", detail="invalid_output"
        ) from None
    if final.route == "staff":
        return SlotAnswer(
            outcome="routed_to_staff",
            injection_suspected=final.injection_suspected,
            tool_calls=calls,
        )
    starts_at = _local(final.date, final.start, ctx.zone)
    if starts_at is None or (final.service, final.practitioner, starts_at) not in offered:
        # A slot the tool never returned is dropped, whatever the model claims (ADR-0004).
        return SlotAnswer(
            outcome="no_valid_proposal",
            injection_suspected=final.injection_suspected,
            tool_calls=calls,
        )
    return SlotAnswer(
        outcome="proposed",
        service=final.service,
        practitioner=final.practitioner,
        starts_at=starts_at,
        injection_suspected=final.injection_suspected,
        tool_calls=calls,
    )


def _strip_fence(text: str) -> str:
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, flags=re.DOTALL)
    return match.group(1) if match else text.strip()


def _local(day: str, start: str, zone: ZoneInfo) -> datetime | None:
    try:
        return datetime.combine(date.fromisoformat(day), time.fromisoformat(start), tzinfo=zone)
    except ValueError:
        return None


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


__all__ = [
    "MAX_TOOL_CALLS",
    "SLOT_PROMPT_NAME",
    "SLOT_PROMPT_VERSION",
    "FindDay",
    "ProposalContext",
    "ProposalService",
    "SlotAnswer",
    "build_request",
    "propose_with_tools",
]
