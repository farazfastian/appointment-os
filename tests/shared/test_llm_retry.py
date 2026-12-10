"""US-15 follow-up: busy providers (429, 503) get a short retry; other errors don't."""

import httpx
import pytest

from app.shared.llm import LLMRequest, LLMUnavailable, OpenAICompatibleClient

REQUEST = LLMRequest(system="s", user="u", schema_name="x")
OK = {"model": "m", "choices": [{"message": {"content": "{}"}}]}


def client(statuses: list[int], waits: list[float]) -> tuple[OpenAICompatibleClient, list[int]]:
    calls: list[int] = []

    def handle(request: httpx.Request) -> httpx.Response:
        status = statuses[len(calls)]
        calls.append(status)
        return httpx.Response(status, json=OK if status == 200 else {})

    return (
        OpenAICompatibleClient(
            base_url="https://llm.example/",
            api_key="k",
            model="m",
            http=httpx.Client(transport=httpx.MockTransport(handle)),
            sleep=waits.append,
        ),
        calls,
    )


@pytest.mark.parametrize("busy", [429, 503])
def test_busy_provider_is_retried(busy: int) -> None:
    waits: list[float] = []
    llm, calls = client([busy, busy, 200], waits)
    assert llm.complete(REQUEST).text == "{}"
    assert calls == [busy, busy, 200]
    assert waits == [1.0, 2.0]


def test_gives_up_after_three_attempts() -> None:
    llm, calls = client([503, 503, 503], [])
    with pytest.raises(LLMUnavailable) as error:
        llm.complete(REQUEST)
    assert error.value.detail == "http_503"
    assert len(calls) == 3


def test_other_errors_are_not_retried() -> None:
    llm, calls = client([400], [])
    with pytest.raises(LLMUnavailable):
        llm.complete(REQUEST)
    assert calls == [400]
