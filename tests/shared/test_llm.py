"""US-14: the provider-agnostic LLM gateway. No real provider is called."""

import json
from pathlib import Path

import httpx
import pytest

from app.shared.llm import (
    FakeLLMClient,
    LLMBadResponse,
    LLMRequest,
    LLMResponse,
    LLMUnavailable,
    OpenAICompatibleClient,
    load_prompt,
)

KEY = "test-key-not-real"
REQUEST = LLMRequest(
    system="You extract fields.",
    user="Baal katwane hain kal shaam ko",
    schema_name="extraction",
    json_schema={"type": "object", "properties": {"service": {"type": "string"}}},
)


def ok_body(content: str = '{"service": "Haircut"}') -> dict[str, object]:
    return {
        "model": "gemini-test",
        "choices": [{"message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150},
    }


def http_client(handler: httpx.MockTransport) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        base_url="https://llm.example/v1beta/openai/",
        api_key=KEY,
        model="gemini-test",
        http=httpx.Client(transport=handler),
    )


def test_fake_client_returns_scripted_answers_and_records_requests() -> None:
    fake = FakeLLMClient(['{"a": 1}', LLMUnavailable("down")])
    first = fake.complete(REQUEST)
    assert first.text == '{"a": 1}'
    assert first.model == "fake"
    with pytest.raises(LLMUnavailable):
        fake.complete(REQUEST)
    assert fake.requests == [REQUEST, REQUEST]


def test_http_client_sends_schema_and_parses_usage() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=ok_body())

    response = http_client(httpx.MockTransport(handle)).complete(REQUEST)

    assert response == LLMResponse(
        text='{"service": "Haircut"}', model="gemini-test", input_tokens=120, output_tokens=30
    )
    sent = seen[0]
    assert str(sent.url) == "https://llm.example/v1beta/openai/chat/completions"
    assert sent.headers["Authorization"] == f"Bearer {KEY}"
    body = json.loads(sent.content)
    assert body["model"] == "gemini-test"
    assert body["temperature"] == 0
    assert body["messages"] == [
        {"role": "system", "content": "You extract fields."},
        {"role": "user", "content": "Baal katwane hain kal shaam ko"},
    ]
    assert body["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "extraction", "schema": REQUEST.json_schema},
    }


@pytest.mark.parametrize("status", [429, 500, 503])
def test_http_error_raises_unavailable_without_leaking_key(status: int) -> None:
    transport = httpx.MockTransport(lambda r: httpx.Response(status, text=f"oops {KEY}"))
    with pytest.raises(LLMUnavailable) as error:
        http_client(transport).complete(REQUEST)
    assert KEY not in str(error.value)
    assert str(status) in str(error.value)


def test_timeout_raises_unavailable() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LLMUnavailable):
        http_client(httpx.MockTransport(handle)).complete(REQUEST)


@pytest.mark.parametrize(
    "body",
    [{"choices": []}, {"choices": [{"message": {"content": None}}]}, {"unexpected": True}],
)
def test_malformed_body_raises_bad_response(body: dict[str, object]) -> None:
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json=body))
    with pytest.raises(LLMBadResponse):
        http_client(transport).complete(REQUEST)


def test_load_prompt_by_name_and_version(tmp_path: Path) -> None:
    (tmp_path / "extraction").mkdir()
    (tmp_path / "extraction" / "v1.md").write_text("Extract the fields.\n", encoding="utf-8")
    prompt = load_prompt("extraction", "v1", root=tmp_path)
    assert (prompt.name, prompt.version, prompt.text) == ("extraction", "v1", "Extract the fields.")


def test_load_unknown_prompt_version_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_prompt("extraction", "v9", root=tmp_path)
