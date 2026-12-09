# ADR-0007 A provider-agnostic LLM gateway, Gemini free tier first

Status: Accepted (2026-12-09). Applies from Phase 1.

## Context

Phase 1 needs an LLM for field extraction (US-15). This is a learning POC on synthetic data, so cost should be zero where possible, and we want to compare models and providers using the eval set rather than pick one on reputation. ADR-0004 requires every call to go through `app/shared/llm/` and be logged.

## Decision

- `app/shared/llm/` defines one contract, `LLMClient.complete(LLMRequest) -> LLMResponse`, with a `FakeLLMClient` for tests and an `OpenAICompatibleClient` for real calls.
- The real client speaks the OpenAI-style `/chat/completions` format over `httpx` (already a dependency). Gemini, Groq, OpenRouter and Ollama all offer this format, so switching provider or model is a `.env` change (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`). No provider SDK is added.
- First provider: Google Gemini's free tier through its OpenAI-compatible endpoint. Structured output is requested with `response_format: json_schema`, and the answer is still validated with Pydantic on our side, because a schema hint is not a guarantee.
- Calls are made only through `governance.call_llm`, which logs an `AIInteraction` (purpose, entity, model, prompt name and version, outcome, latency, tokens) for every call, success or failure. Prompt and message text are never stored or logged. Prompts are versioned files under `app/shared/llm/prompts/<name>/<version>.md`.
- Temperature 0. Up to two quick retries (after 1s and 2s) only when the provider says it is busy (HTTP 429 or 503), which free tiers often do; other errors fail at once and staff can click again. Thinking models can be given `LLM_REASONING_EFFORT` (for example `low`) to keep calls fast. (Amended 2026-12-09 after the first real Gemini calls.)

## Consequences

- Free to run and easy to switch; the eval can score several providers on the same cases.
- Free tiers can use prompts for training. Acceptable only because all data is synthetic; real customer data would need a paid tier with a no-training agreement (risk AI-05).
- We give up provider-specific features (for example Anthropic's prompt caching) unless a client for that provider is added behind the same contract.
- Error messages from the client never include the API key or the provider's response body.
