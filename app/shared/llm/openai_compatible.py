"""Client for any provider with an OpenAI-style /chat/completions endpoint.

Gemini, Groq, OpenRouter and Ollama all offer one, so a provider switch is a config change.
"""

import time
from collections.abc import Callable
from typing import Any

import httpx

from .client import LLMBadResponse, LLMRequest, LLMResponse, LLMUnavailable, ToolCall

# "Busy" answers (rate limit, overloaded) are worth a short retry; other errors are not.
RETRY_STATUSES = frozenset({429, 503})
RETRY_WAITS = (1.0, 2.0)  # seconds before attempts 2 and 3
# A 429's Retry-After is honoured up to this many seconds (a per-minute limit). A longer
# one (a daily limit) won't clear by waiting, so we fall back to the usual short wait.
MAX_RETRY_AFTER = 60.0


class OpenAICompatibleClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        reasoning_effort: str | None = None,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        # Thinking models (e.g. Gemini 3 Flash) are slow at their default effort; extraction
        # needs little reasoning, so "low" or "minimal" keeps calls fast.
        self.reasoning_effort = reasoning_effort
        self._api_key = api_key
        self._http = http or httpx.Client(timeout=60.0)
        self._sleep = sleep

    def complete(self, request: LLMRequest) -> LLMResponse:
        body: dict[str, Any] = {
            "model": self.model,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
                *request.history,
            ],
        }
        if request.tools:
            body["tools"] = list(request.tools)
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        if request.json_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": request.schema_name, "schema": request.json_schema},
            }
        response = self._post(body)
        for wait in RETRY_WAITS:
            if response.status_code not in RETRY_STATUSES:
                break
            self._sleep(_wait_for(response, wait))
            response = self._post(body)
        if response.status_code != 200:
            # The body is not included: it can echo the request or the key.
            status = response.status_code
            raise LLMUnavailable(f"LLM provider returned HTTP {status}", detail=f"http_{status}")
        return _parse(response)

    def _post(self, body: dict[str, Any]) -> httpx.Response:
        try:
            return self._http.post(
                self.url, json=body, headers={"Authorization": f"Bearer {self._api_key}"}
            )
        except httpx.HTTPError as error:
            name = type(error).__name__
            raise LLMUnavailable(f"LLM request failed: {name}", detail=name) from None


def _wait_for(response: httpx.Response, default: float) -> float:
    if response.status_code != 429:
        return default
    try:
        asked = float(response.headers.get("retry-after", ""))
    except ValueError:
        return default
    return asked if default <= asked <= MAX_RETRY_AFTER else default


def _parse(response: httpx.Response) -> LLMResponse:
    try:
        data = response.json()
        message = data["choices"][0]["message"]
        text = message.get("content")
        calls = tuple(
            ToolCall(
                id=str(call["id"]),
                name=str(call["function"]["name"]),
                arguments=str(call["function"].get("arguments") or "{}"),
            )
            for call in message.get("tool_calls") or ()
        )
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise LLMBadResponse("LLM response had no message content", detail="no_content") from None
    # A tool-calling turn may have no text; any other turn must have some.
    if not isinstance(text, str) and not calls:
        raise LLMBadResponse("LLM response had no message content", detail="no_content")
    usage = data.get("usage") or {}
    return LLMResponse(
        text=text if isinstance(text, str) else "",
        model=str(data.get("model", "")),
        input_tokens=usage.get("prompt_tokens"),
        output_tokens=usage.get("completion_tokens"),
        tool_calls=calls,
    )
