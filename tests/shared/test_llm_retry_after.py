"""US-19 follow-up: on 429, wait as long as the provider's Retry-After asks, up to a cap.

Tool use makes several calls per case, so free-tier per-minute limits are hit more often.
"""

import httpx
import pytest

from app.shared.llm import LLMRequest, OpenAICompatibleClient

REQUEST = LLMRequest(system="s", user="u", schema_name="x")
OK = {"model": "m", "choices": [{"message": {"content": "{}"}}]}


def client(retry_after: str | None, waits: list[float]) -> OpenAICompatibleClient:
    calls: list[int] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            headers = {"retry-after": retry_after} if retry_after is not None else {}
            return httpx.Response(429, json={}, headers=headers)
        return httpx.Response(200, json=OK)

    return OpenAICompatibleClient(
        base_url="https://llm.example/",
        api_key="k",
        model="m",
        http=httpx.Client(transport=httpx.MockTransport(handle)),
        sleep=waits.append,
    )


@pytest.mark.parametrize(
    ("header", "wait"),
    [
        ("7.5", 7.5),  # the provider's own wait
        ("0.2", 1.0),  # never shorter than our usual first wait
        ("3600", 1.0),  # a daily limit: waiting won't help, so don't hang
        ("soon", 1.0),  # unreadable: our usual wait
        (None, 1.0),
    ],
)
def test_429_waits_for_retry_after_within_a_cap(header: str | None, wait: float) -> None:
    waits: list[float] = []
    assert client(header, waits).complete(REQUEST).text == "{}"
    assert waits == [wait]
