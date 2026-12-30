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
    # Tool use (US-19): tool definitions in OpenAI's format, and the turns after `user`
    # (the model's tool calls and our results), built with assistant_message/tool_message.
    tools: tuple[dict[str, Any], ...] = ()
    history: tuple[dict[str, Any], ...] = ()


class ToolCall(BaseModel):
    """The model asking us to run one of our tools. `arguments` is the model's raw JSON."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    arguments: str


class LLMResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_calls: tuple[ToolCall, ...] = ()


def assistant_message(response: LLMResponse) -> dict[str, Any]:
    """The model's turn, echoed back so it sees its own tool calls in the next request."""
    return {
        "role": "assistant",
        "content": response.text,
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }
            for call in response.tool_calls
        ],
    }


def tool_message(call_id: str, content: str) -> dict[str, Any]:
    """Our tool's result for one of the model's calls."""
    return {"role": "tool", "tool_call_id": call_id, "content": content}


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
