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
