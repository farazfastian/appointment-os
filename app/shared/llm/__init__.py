"""LLM gateway: the only way the app talks to a model (ADR-0004, ADR-0007).

Calls are made through `app.modules.governance.call_llm`, which logs each one.
"""

from .client import (
    LLMBadResponse,
    LLMClient,
    LLMError,
    LLMRequest,
    LLMResponse,
    LLMUnavailable,
    ToolCall,
    assistant_message,
    tool_message,
)
from .fake import FakeLLMClient
from .openai_compatible import OpenAICompatibleClient
from .prompts import Prompt, load_prompt

__all__ = [
    "FakeLLMClient",
    "LLMBadResponse",
    "LLMClient",
    "LLMError",
    "LLMRequest",
    "LLMResponse",
    "LLMUnavailable",
    "OpenAICompatibleClient",
    "Prompt",
    "ToolCall",
    "assistant_message",
    "load_prompt",
    "tool_message",
]
