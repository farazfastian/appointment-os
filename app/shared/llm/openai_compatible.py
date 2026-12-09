"""Client for any provider with an OpenAI-style /chat/completions endpoint.

Gemini, Groq, OpenRouter and Ollama all offer one, so a provider switch is a config change.
"""

from typing import Any

import httpx

from .client import LLMBadResponse, LLMRequest, LLMResponse, LLMUnavailable


class OpenAICompatibleClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        reasoning_effort: str | None = None,
        http: httpx.Client | None = None,
    ) -> None:
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        # Thinking models (e.g. Gemini 3 Flash) are slow at their default effort; extraction
        # needs little reasoning, so "low" or "minimal" keeps calls fast.
        self.reasoning_effort = reasoning_effort
        self._api_key = api_key
        self._http = http or httpx.Client(timeout=60.0)

    def complete(self, request: LLMRequest) -> LLMResponse:
        body: dict[str, Any] = {
            "model": self.model,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
        }
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        if request.json_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": request.schema_name, "schema": request.json_schema},
            }
        try:
            response = self._http.post(
                self.url, json=body, headers={"Authorization": f"Bearer {self._api_key}"}
            )
        except httpx.HTTPError as error:
            name = type(error).__name__
            raise LLMUnavailable(f"LLM request failed: {name}", detail=name) from None
        if response.status_code != 200:
            # The body is not included: it can echo the request or the key.
            status = response.status_code
            raise LLMUnavailable(f"LLM provider returned HTTP {status}", detail=f"http_{status}")
        return _parse(response)


def _parse(response: httpx.Response) -> LLMResponse:
    try:
        data = response.json()
        text = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise LLMBadResponse("LLM response had no message content", detail="no_content") from None
    if not isinstance(text, str):
        raise LLMBadResponse("LLM response had no message content", detail="no_content")
    usage = data.get("usage") or {}
    return LLMResponse(
        text=text,
        model=str(data.get("model", "")),
        input_tokens=usage.get("prompt_tokens"),
        output_tokens=usage.get("completion_tokens"),
    )
