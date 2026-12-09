"""The LLM client contract. Every provider sits behind `LLMClient` (ADR-0004, ADR-0007)."""

from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict


class LLMRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    system: str
    user: str
    schema_name: str
    json_schema: dict[str, Any] | None = None
    max_tokens: int = 600
    temperature: float = 0.0


class LLMResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class LLMError(Exception):
    """Base for gateway errors. Messages never include keys or message text.

    `detail` is a short, safe reason for logs and staff, such as "http_404" or "ReadTimeout".
    """

    def __init__(self, message: str, *, detail: str = "") -> None:
        super().__init__(message)
        self.detail = detail


class LLMUnavailable(LLMError):
    """The provider could not be reached, timed out or returned an HTTP error."""


class LLMBadResponse(LLMError):
    """The provider answered, but not with usable output."""


class LLMClient(Protocol):
    def complete(self, request: LLMRequest) -> LLMResponse: ...
