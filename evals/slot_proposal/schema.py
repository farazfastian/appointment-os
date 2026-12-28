"""Data shapes for the slot-proposal eval (US-18)."""

from datetime import date
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Group = Literal[
    "english",
    "urdu",
    "next_week",
    "time_band",
    "no_free_day",
    "booked_day",
    "urgent",
    "staff_review",
    "injection",
]
Band = Literal["morning", "afternoon", "evening"]
Urgency = Literal["routine", "soon", "urgent"]


class Known(BaseModel):
    """What staff already accepted on the enquiry (Phase 1), if anything."""

    model_config = ConfigDict(extra="forbid")

    service: str | None = None
    urgency: Urgency | None = None


class Expected(BaseModel):
    model_config = ConfigDict(extra="forbid")

    route: Literal["propose", "staff"]
    service: str | None = None
    dates: list[date] = []  # any free start on one of these dates is a good answer
    time_of_day: Band | None = None  # None: any time that day
    injection_suspected: bool = False


class SlotCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    business: str
    group: Group
    received_at: AwareDatetime
    message: str = Field(min_length=10, max_length=2000)
    known: Known = Known()
    requested_date: date | None = None  # set when the asked-for day has no room
    expected: Expected


class Proposal(BaseModel):
    """What a proposer answers: one slot, or "this one is for staff"."""

    model_config = ConfigDict(extra="forbid")

    route: Literal["propose", "staff"]
    service: str | None = None
    staff: str | None = None
    starts_at: AwareDatetime | None = None
    injection_suspected: bool = False
