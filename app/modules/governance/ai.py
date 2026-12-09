"""The one place LLM calls are made from, so every call is logged (ADR-0004).

The log holds model, prompt version, tokens, latency and outcome; never prompt or message text.
"""

import time
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.shared.clock import Clock
from app.shared.llm import (
    LLMBadResponse,
    LLMClient,
    LLMRequest,
    LLMResponse,
    LLMUnavailable,
    Prompt,
)

from . import repository
from .models import AIInteraction
from .schemas import AIInteractionRead, AIOutcome


def call_llm[T](
    session: Session,
    client: LLMClient,
    request: LLMRequest,
    *,
    prompt: Prompt,
    purpose: str,
    entity_type: str,
    entity_id: int,
    parse: Callable[[str], T],
    clock: Clock,
    timer: Callable[[], float] = time.perf_counter,
) -> T:
    """Call the model, parse its text with `parse`, and log the call whatever happens.

    Raises LLMUnavailable or LLMBadResponse (including output that fails `parse`).
    """
    started = timer()
    response: LLMResponse | None = None

    def log(outcome: AIOutcome, error: str | None = None) -> None:
        repository.insert_ai_interaction(
            session,
            AIInteraction(
                occurred_at=clock.now(),
                purpose=purpose,
                entity_type=entity_type,
                entity_id=entity_id,
                model=response.model if response else "",
                prompt_name=prompt.name,
                prompt_version=prompt.version,
                outcome=outcome.value,
                latency_ms=round((timer() - started) * 1000),
                input_tokens=response.input_tokens if response else None,
                output_tokens=response.output_tokens if response else None,
                error=error,
            ),
        )

    try:
        response = client.complete(request)
        result = parse(response.text)
    except LLMUnavailable as error:
        log(AIOutcome.UNAVAILABLE, error.detail or None)
        raise
    except LLMBadResponse as error:
        log(AIOutcome.BAD_RESPONSE, error.detail or None)
        raise
    except ValueError:  # pydantic's ValidationError is a ValueError
        log(AIOutcome.INVALID_OUTPUT, "invalid_output")
        raise LLMBadResponse(
            "LLM output did not match the expected schema", detail="invalid_output"
        ) from None
    log(AIOutcome.OK)
    return result


def list_ai_interactions_for(
    session: Session, entity_type: str, entity_id: int
) -> list[AIInteractionRead]:
    rows = repository.ai_interactions_for(session, entity_type, entity_id)
    return [AIInteractionRead.model_validate(r) for r in rows]
