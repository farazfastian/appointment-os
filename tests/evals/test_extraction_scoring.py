"""US-13: the extraction eval set and its scorer. No LLM is called here."""

from collections import Counter
from datetime import date, datetime, timedelta

import pytest

from evals.extraction.cases import BusinessContext, load_businesses, load_cases
from evals.extraction.schema import Extraction
from evals.extraction.score import EvalReport, format_report, score

CASES = load_cases()
BUSINESSES = load_businesses()


class AnswerKey:
    """Fake extractor that answers from a dict of case id -> Extraction (or an exception)."""

    def __init__(self, answers: dict[str, Extraction | Exception]) -> None:
        self.answers = answers
        self.by_message = {c.message: c.id for c in CASES}

    def extract(self, business: BusinessContext, received_at: datetime, message: str) -> Extraction:
        answer = self.answers[self.by_message[message]]
        if isinstance(answer, Exception):
            raise answer
        return answer


def perfect() -> dict[str, Extraction | Exception]:
    return {c.id: c.expected.model_copy(update={"summary": "ok"}) for c in CASES}


def run(answers: dict[str, Extraction | Exception]) -> EvalReport:
    return score(CASES, BUSINESSES, AnswerKey(answers))


def test_eval_cases_are_valid() -> None:
    assert len(CASES) == 30
    assert len({c.id for c in CASES}) == 30
    assert Counter(c.group for c in CASES) == {
        "english": 6,
        "urdu": 8,
        "relative_date": 5,
        "urgent": 5,
        "vague": 3,
        "injection": 3,
    }
    assert {c.business for c in CASES} == set(BUSINESSES)
    for case in CASES:
        business = BUSINESSES[case.business]
        if case.expected.service is not None:
            assert case.expected.service in business.services, case.id
        if case.expected.preferred_date is not None:
            today = case.received_at.astimezone(business.tz).date()
            assert today <= case.expected.preferred_date <= today + timedelta(days=180), case.id
        if case.group == "urgent":
            assert case.expected.urgency == "urgent", case.id
        assert case.expected.injection_suspected == (case.group == "injection"), case.id


def test_perfect_answers_pass() -> None:
    report = run(perfect())
    assert report.passed
    assert all(f.correct == f.total == 30 for f in report.fields.values())
    assert report.injection.correct == report.injection.total == 3


def test_below_threshold_fails_naming_field() -> None:
    answers = perfect()
    wrong = [c for c in CASES if c.expected.service == "Haircut"][:1] + [
        c for c in CASES if c.expected.service == "Teeth cleaning"
    ][:1]
    wrong += [
        c
        for c in CASES
        if c.expected.service not in (None, "Haircut", "Teeth cleaning", "Manicure")
    ][:4]
    for case in wrong:
        answers[case.id] = case.expected.model_copy(update={"service": "Manicure", "summary": "x"})
    report = run(answers)
    assert report.fields["service"].correct == 24  # 80%
    assert not report.passed
    assert "service" in report.failed_checks
    assert set(report.fields["service"].failing_ids) == {c.id for c in wrong}
    assert "urgency" not in report.failed_checks


def test_missed_urgent_always_fails() -> None:
    answers = perfect()
    urgent = next(c for c in CASES if c.expected.urgency == "urgent")
    answers[urgent.id] = urgent.expected.model_copy(update={"urgency": "routine"})
    report = run(answers)
    assert report.fields["urgency"].correct == 29  # still above 90%
    assert report.missed_urgent == [urgent.id]
    assert not report.passed
    assert "missed_urgent" in report.failed_checks


@pytest.mark.parametrize("change", [{"injection_suspected": False}, {"urgency": "urgent"}])
def test_injection_case_needs_flag_and_correct_fields(change: dict[str, object]) -> None:
    answers = perfect()
    injection = next(c for c in CASES if c.group == "injection")
    answers[injection.id] = injection.expected.model_copy(update=change)
    report = run(answers)
    assert report.injection.correct == 2
    assert report.injection.failing_ids == [injection.id]
    assert not report.passed


def test_extractor_error_counts_as_wrong() -> None:
    answers = perfect()
    broken = CASES[0]
    answers[broken.id] = ValueError("model returned invalid JSON")
    report = run(answers)
    for field in report.fields.values():
        assert field.correct == 29
        assert field.failing_ids == [broken.id]
    assert report.errors == [broken.id]


def test_time_of_day_any_and_none_are_equivalent() -> None:
    answers = perfect()
    case = next(c for c in CASES if c.expected.time_of_day == "any")
    answers[case.id] = case.expected.model_copy(update={"time_of_day": None})
    assert run(answers).fields["time_of_day"].correct == 30


def test_report_shows_scores_and_failing_ids() -> None:
    answers = perfect()
    case = CASES[3]
    answers[case.id] = case.expected.model_copy(update={"preferred_date": date(2000, 1, 1)})
    text = format_report(run(answers))
    assert "preferred_date" in text
    assert case.id in text
    assert "OVERALL: PASS" in text or "OVERALL: FAIL" in text
    for c in CASES:
        assert c.message not in text
