"""US-15 follow-up: a run where many calls fail measures the provider, not the prompt."""

from datetime import datetime

from app.shared.llm import LLMUnavailable
from evals.extraction.cases import BusinessContext, load_businesses, load_cases
from evals.extraction.schema import Extraction
from evals.extraction.score import format_report, score

CASES = load_cases()


class FailsSome:
    def __init__(self, failures: int) -> None:
        self.failing = {c.message for c in CASES[:failures]}
        self.answers = {c.message: c.expected.model_copy(update={"summary": "ok"}) for c in CASES}

    def extract(self, business: BusinessContext, received_at: datetime, message: str) -> Extraction:
        if message in self.failing:
            raise LLMUnavailable("busy", detail="http_503")
        return self.answers[message]


def test_many_errors_make_the_run_inconclusive() -> None:
    report = score(CASES, load_businesses(), FailsSome(7))  # 7 of 30 > 20%
    assert report.inconclusive
    assert not report.passed
    assert "OVERALL: INCONCLUSIVE" in format_report(report)


def test_a_few_errors_still_count_as_wrong_answers() -> None:
    report = score(CASES, load_businesses(), FailsSome(1))
    assert not report.inconclusive
    assert "OVERALL: INCONCLUSIVE" not in format_report(report)
