"""US-15b: the report shows what the model answered on failing cases, without message text."""

from datetime import date

from app.modules.enquiries import PROMPT_NAME
from app.shared.llm.prompts import load_prompt
from evals.extraction.score import format_report, score
from tests.evals.test_extraction_scoring import BUSINESSES, CASES, AnswerKey, perfect


def test_report_shows_expected_and_actual_values_for_failures() -> None:
    answers = perfect()
    by_id = {c.id: c for c in CASES}
    answers["salon-ur-02"] = by_id["salon-ur-02"].expected.model_copy(update={"urgency": "soon"})
    answers["dental-rd-02"] = by_id["dental-rd-02"].expected.model_copy(
        update={"preferred_date": date(2026, 12, 21)}
    )

    text = format_report(score(CASES, BUSINESSES, AnswerKey(answers)))

    assert "salon-ur-02: urgency expected routine, got soon" in text
    assert "dental-rd-02: preferred_date expected 2026-12-14, got 2026-12-21" in text
    for case in CASES:
        assert case.message not in text


def test_report_lists_no_details_when_all_correct() -> None:
    text = format_report(score(CASES, BUSINESSES, AnswerKey(perfect())))

    assert "expected" not in text


def test_prompt_v2_exists_and_defines_next_week() -> None:
    prompt = load_prompt(PROMPT_NAME, "v2")

    assert "calendar week" in prompt.text
