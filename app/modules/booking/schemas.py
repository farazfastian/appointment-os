from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

TimeOfDayFilter = Literal["morning", "afternoon", "evening", "any"]


class FreeSlot(BaseModel):
    """A start time where one practitioner has enough back-to-back free blocks for a service."""

    staff_id: int
    staff_name: str
    starts_at: datetime
    ends_at: datetime


class AppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    enquiry_id: int
    customer_id: int
    service_id: int
    staff_id: int
    starts_at: datetime
    ends_at: datetime
    status: str


class SlotProposalRead(BaseModel):
    """An AI-proposed slot, as staff see it. Nothing is booked until staff approve (US-20)."""

    id: int
    enquiry_id: int
    status: str
    service_id: int
    service_name: str
    staff_id: int
    staff_name: str
    starts_at: datetime
    ends_at: datetime
    injection_suspected: bool
    model: str
    prompt_version: str
    created_at: datetime


class SlotProposalResult(BaseModel):
    """What Propose slot returns: a proposal, or why there is none."""

    outcome: Literal["proposed", "routed_to_staff", "no_valid_proposal"]
    proposal: SlotProposalRead | None = None
