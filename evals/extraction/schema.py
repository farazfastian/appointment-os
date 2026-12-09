"""Data shapes for the extraction eval. `Extraction` is the app's own schema (US-15)."""

from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.modules.enquiries import Extraction

Group = Literal["english", "urdu", "relative_date", "urgent", "vague", "injection"]


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    business: str
    group: Group
    received_at: AwareDatetime
    message: str = Field(min_length=10, max_length=2000)
    expected: Extraction


__all__ = ["EvalCase", "Extraction", "Group"]
