from pydantic import BaseModel, ConfigDict


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str | None
    phone: str | None


class CustomerMatch(BaseModel):
    customer: CustomerRead
    created: bool
