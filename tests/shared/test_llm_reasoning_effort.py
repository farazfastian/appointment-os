"""US-15 follow-up: thinking models can be told to think less, which keeps extraction fast."""

import json

import httpx

from app.shared.llm import LLMRequest, OpenAICompatibleClient

REQUEST = LLMRequest(system="s", user="u", schema_name="x")
OK = {"model": "m", "choices": [{"message": {"content": "{}"}}]}


def sent_body(reasoning_effort: str | None) -> dict[str, object]:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=OK)

    client = OpenAICompatibleClient(
        base_url="https://llm.example/",
        api_key="k",
        model="m",
        reasoning_effort=reasoning_effort,
        http=httpx.Client(transport=httpx.MockTransport(handle)),
    )
    client.complete(REQUEST)
    return dict(json.loads(seen[0].content))


def test_reasoning_effort_is_sent_when_configured() -> None:
    assert sent_body("low")["reasoning_effort"] == "low"


def test_reasoning_effort_is_left_out_by_default() -> None:
    assert "reasoning_effort" not in sent_body(None)
