from pydantic import BaseModel, ConfigDict


class BusinessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    vertical: str
    timezone: str
    opening_hours: dict[str, list[str] | None]


class ServiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    duration_minutes: int
    price_pkr: int | None
    requires_staff_review: bool


class StaffRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    display_name: str
    role: str
    job_title: str
