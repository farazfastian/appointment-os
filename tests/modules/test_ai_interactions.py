"""US-14: every LLM call is logged as an AIInteraction, with no message text."""

import json
from collections.abc import Iterator

import pytest
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from app.modules.governance import call_llm, list_ai_interactions_for
from app.shared.clock import FixedClock
from app.shared.llm import FakeLLMClient, LLMBadResponse, LLMRequest, LLMUnavailable, Prompt
from app.shared.tenancy import set_tenant

SECRET_TEXT = "Ayesha Khan 03001234567 daant dard"
PROMPT = Prompt(name="extraction", version="v1", text="Extract the fields.")
REQUEST = LLMRequest(system=PROMPT.text, user=SECRET_TEXT, schema_name="extraction")


class Answer(BaseModel):
    service: str


class Ticks:
    """A fake monotonic timer: 0.0 s, then 0.25 s."""

    def __init__(self) -> None:
        self.values = iter([0.0, 0.25])

    def __call__(self) -> float:
        return next(self.values)


def call(session: Session, fake: FakeLLMClient, clock: FixedClock) -> Answer:
    return call_llm(
        session,
        fake,
        REQUEST,
        prompt=PROMPT,
        purpose="enquiry_extraction",
        entity_type="enquiry",
        entity_id=7,
        parse=Answer.model_validate_json,
        clock=clock,
        timer=Ticks(),
    )


@pytest.fixture
def salon_session(session_factory: sessionmaker[Session], salon_id: int) -> Iterator[Session]:
    with session_factory() as session:
        set_tenant(session, salon_id)
        yield session


def test_successful_call_is_logged(dental_session: Session, clock: FixedClock) -> None:
    answer = call(dental_session, FakeLLMClient(['{"service": "Filling"}']), clock)

    assert answer == Answer(service="Filling")
    [row] = list_ai_interactions_for(dental_session, "enquiry", 7)
    assert row.purpose == "enquiry_extraction"
    assert (row.prompt_name, row.prompt_version, row.model) == ("extraction", "v1", "fake")
    assert row.outcome == "ok"
    assert row.latency_ms == 250
    assert row.input_tokens is not None and row.output_tokens is not None
    assert row.occurred_at == clock.now()


@pytest.mark.parametrize(
    ("scripted", "outcome", "error"),
    [
        (LLMUnavailable("provider down"), "unavailable", LLMUnavailable),
        (LLMBadResponse("no choices"), "bad_response", LLMBadResponse),
        ('{"wrong": 1}', "invalid_output", LLMBadResponse),
        ("not json at all", "invalid_output", LLMBadResponse),
    ],
)
def test_failed_call_is_logged_and_raises(
    dental_session: Session,
    clock: FixedClock,
    scripted: str | Exception,
    outcome: str,
    error: type[Exception],
) -> None:
    with pytest.raises(error):
        call(dental_session, FakeLLMClient([scripted]), clock)
    [row] = list_ai_interactions_for(dental_session, "enquiry", 7)
    assert row.outcome == outcome


def test_log_holds_no_message_text(dental_session: Session, clock: FixedClock) -> None:
    call(dental_session, FakeLLMClient(['{"service": "Filling"}']), clock)
    [row] = list_ai_interactions_for(dental_session, "enquiry", 7)
    stored = json.dumps(row.model_dump(mode="json"))
    for fragment in ["Ayesha", "03001234567", "daant", "Filling", "Extract the fields"]:
        assert fragment not in stored


def test_interactions_stay_within_business(
    dental_session: Session, salon_session: Session, clock: FixedClock
) -> None:
    call(dental_session, FakeLLMClient(['{"service": "Filling"}']), clock)
    dental_session.commit()
    assert list_ai_interactions_for(salon_session, "enquiry", 7) == []
