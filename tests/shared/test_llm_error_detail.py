"""US-15 follow-up: failures carry a short, safe reason (status code or error type)."""

import httpx
import pytest

from app.shared.llm import LLMBadResponse, LLMRequest, LLMUnavailable, OpenAICompatibleClient

REQUEST = LLMRequest(system="s", user="u", schema_name="x")


def client(handler: httpx.MockTransport) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        base_url="https://llm.example/",
        api_key="k",
        model="m",
        http=httpx.Client(transport=handler),
    )


def test_http_error_detail_is_the_status_code() -> None:
    transport = httpx.MockTransport(lambda r: httpx.Response(404, text="model not found"))
    with pytest.raises(LLMUnavailable) as error:
        client(transport).complete(REQUEST)
    assert error.value.detail == "http_404"


def test_timeout_detail_is_the_error_type() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LLMUnavailable) as error:
        client(httpx.MockTransport(handle)).complete(REQUEST)
    assert error.value.detail == "ReadTimeout"


def test_bad_response_detail() -> None:
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json={"choices": []}))
    with pytest.raises(LLMBadResponse) as error:
        client(transport).complete(REQUEST)
    assert error.value.detail == "no_content"
