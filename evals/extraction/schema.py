"""Data shapes for the extraction eval. US-15 moves `Extraction` into the app."""

from datetime import date as Date
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Urgency = Literal["routine", "soon", "urgent"]
TimeOfDay = Literal["morning", "afternoon", "evening", "any"]
Group = Literal["english", "urdu", "relative_date", "urgent", "vague", "injection"]


class Extraction(BaseModel):
    """What the AI must return for one enquiry message."""

    model_config = ConfigDict(extra="forbid")

    service: str | None
    urgency: Urgency
    preferred_date: Date | None
    time_of_day: TimeOfDay | None
    summary: str = ""
    injection_suspected: bool


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    business: str
    group: Group
    received_at: AwareDatetime
    message: str = Field(min_length=10, max_length=2000)
    expected: Extraction
