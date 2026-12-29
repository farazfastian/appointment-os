"""A scripted client for tests: returns answers in order and records every request.

An answer is text, a full LLMResponse (to script tool calls) or an exception to raise.
"""

from collections import deque

from .client import LLMRequest, LLMResponse


class FakeLLMClient:
    def __init__(self, script: list[str | LLMResponse | Exception]) -> None:
        self.script: deque[str | LLMResponse | Exception] = deque(script)
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        answer = self.script.popleft()
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, LLMResponse):  # e.g. a scripted tool call
            return answer
        return LLMResponse(text=answer, model="fake", input_tokens=0, output_tokens=0)
