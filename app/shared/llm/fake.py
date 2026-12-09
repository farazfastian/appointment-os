"""A scripted client for tests: returns answers in order and records every request."""

from collections import deque

from .client import LLMRequest, LLMResponse


class FakeLLMClient:
    def __init__(self, script: list[str | Exception]) -> None:
        self.script: deque[str | Exception] = deque(script)
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        answer = self.script.popleft()
        if isinstance(answer, Exception):
            raise answer
        return LLMResponse(text=answer, model="fake", input_tokens=0, output_tokens=0)
