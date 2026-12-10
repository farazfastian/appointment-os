"""US-15: the eval's `llm` extractor goes through the same request and checks as the app."""

from app.shared.llm import FakeLLMClient
from evals.extraction.cases import load_businesses, load_cases
from evals.extraction.score import score
from evals.run_extraction import LLMExtractor


def test_llm_extractor_scores_perfectly_when_the_model_answers_the_labels() -> None:
    cases = load_cases()
    answers: list[str | Exception] = []
    for case in cases:
        e = case.expected
        answers.append(
            e.model_copy(update={"summary": "ok"})
            .model_dump_json()
            .replace('"service":null', '"service":"none"')
            .replace('"preferred_date":null', '"preferred_date":"none"')
            .replace('"time_of_day":null', '"time_of_day":"none"')
        )
    fake = FakeLLMClient(answers)
    report = score(cases, load_businesses(), LLMExtractor(fake))
    assert report.passed, report.failed_checks
    assert len(fake.requests) == 30
