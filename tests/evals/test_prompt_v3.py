"""US-15b: injection-flag misses are shown too, and prompt v3 exists."""

from app.modules.enquiries import PROMPT_NAME
from app.shared.llm.prompts import load_prompt
from evals.extraction.score import format_report, score
from tests.evals.test_extraction_scoring import BUSINESSES, CASES, AnswerKey, perfect


def test_report_shows_a_missing_injection_flag() -> None:
    answers = perfect()
    case = next(c for c in CASES if c.id == "salon-inj-01")
    answers[case.id] = case.expected.model_copy(update={"injection_suspected": False})

    text = format_report(score(CASES, BUSINESSES, AnswerKey(answers)))

    assert "salon-inj-01: injection_suspected expected True, got False" in text


def test_prompt_v3_tells_the_model_to_use_the_calendar() -> None:
    prompt = load_prompt(PROMPT_NAME, "v3")

    assert "Calendar" in prompt.text
