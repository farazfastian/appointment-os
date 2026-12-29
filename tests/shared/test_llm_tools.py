"""US-19: the gateway sends tools and a conversation, and parses the model's tool calls."""

import json

import httpx

from app.shared.llm import (
    FakeLLMClient,
    LLMRequest,
    LLMResponse,
    OpenAICompatibleClient,
    ToolCall,
    assistant_message,
    tool_message,
)

TOOL = {
    "type": "function",
    "function": {
        "name": "find_free_slots",
        "description": "List free starts.",
        "parameters": {"type": "object", "properties": {"service": {"type": "string"}}},
    },
}
CALL = ToolCall(id="call_1", name="find_free_slots", arguments='{"service": "Haircut"}')


def client_for(handler: httpx.MockTransport) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        base_url="https://llm.example/v1",
        api_key="test-key-not-real",
        model="tool-test",
        http=httpx.Client(transport=handler),
    )


def test_gateway_sends_tools_and_parses_tool_calls() -> None:
    seen: list[dict[str, object]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        message = {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "find_free_slots", "arguments": '{"service": "Haircut"}'},
                }
            ],
        }
        return httpx.Response(200, json={"model": "tool-test", "choices": [{"message": message}]})

    earlier = LLMResponse(text="", model="tool-test", tool_calls=(CALL,))
    request = LLMRequest(
        system="You propose slots.",
        user="Haircut on Friday",
        schema_name="slot_proposal",
        tools=(TOOL,),
        history=(assistant_message(earlier), tool_message("call_1", '[{"date": "2026-12-11"}]')),
    )

    response = client_for(httpx.MockTransport(handle)).complete(request)

    assert response.tool_calls == (CALL,)
    assert response.text == ""
    body = seen[0]
    assert body["tools"] == [TOOL]
    assert "response_format" not in body
    assert body["messages"] == [
        {"role": "system", "content": "You propose slots."},
        {"role": "user", "content": "Haircut on Friday"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "find_free_slots", "arguments": '{"service": "Haircut"}'},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "call_1", "content": '[{"date": "2026-12-11"}]'},
    ]


def test_fake_client_can_script_tool_calls() -> None:
    scripted = LLMResponse(text="", model="fake", tool_calls=(CALL,))
    fake = FakeLLMClient([scripted, '{"route": "staff"}'])
    request = LLMRequest(system="s", user="u", schema_name="x", tools=(TOOL,))

    assert fake.complete(request).tool_calls == (CALL,)
    assert fake.complete(request).text == '{"route": "staff"}'
