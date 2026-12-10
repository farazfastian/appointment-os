"""Run the extraction eval and print the report.

    uv run python -m evals.run_extraction --extractor stub
    uv run python -m evals.run_extraction --extractor llm [--model gemini-3.8-flash] [--delay 5]

`llm` calls the provider configured in .env (LLM_BASE_URL, LLM_MODEL, LLM_API_KEY) with the
same prompt, request and output checks as the app. Exits 1 when any pass bar is missed,
and 2 when over 20% of calls failed (the run is inconclusive).
Prints case ids only, never message text.
"""

import argparse
import sys
import time
from datetime import datetime

from app.config import get_settings
from app.modules.enquiries import (
    PROMPT_NAME,
    PROMPT_VERSION,
    ExtractionContext,
    build_request,
    parse_extraction,
)
from app.shared.llm import LLMClient, OpenAICompatibleClient, load_prompt
from evals.extraction.cases import BusinessContext, load_businesses, load_cases
from evals.extraction.schema import Extraction
from evals.extraction.score import Extractor, format_report, score


class StubExtractor:
    """Deliberately naive baseline: always 'no service, routine'. It should fail."""

    def extract(self, business: BusinessContext, received_at: datetime, message: str) -> Extraction:
        return Extraction(
            service=None,
            urgency="routine",
            preferred_date=None,
            time_of_day=None,
            summary="stub",
            injection_suspected=False,
        )


class LLMExtractor:
    """The app's extraction path, minus the database: same prompt, request and checks."""

    def __init__(
        self, client: LLMClient, prompt_version: str = PROMPT_VERSION, delay: float = 0.0
    ) -> None:
        self.client = client
        self.prompt = load_prompt(PROMPT_NAME, prompt_version)
        self.delay = delay  # seconds between calls, to stay under free-tier rate limits

    def extract(self, business: BusinessContext, received_at: datetime, message: str) -> Extraction:
        ctx = ExtractionContext(
            business_name=business.name,
            timezone=str(business.tz),
            services=business.services,
            received_at=received_at,
        )
        if self.delay:
            time.sleep(self.delay)
        response = self.client.complete(build_request(self.prompt, ctx, message))
        return parse_extraction(response.text, ctx)


def make_extractor(
    name: str, model: str | None, prompt_version: str, delay: float = 0.0
) -> Extractor:
    if name == "stub":
        return StubExtractor()
    settings = get_settings()
    if not settings.llm_api_key:
        raise SystemExit("Set LLM_API_KEY in .env first (see .env.example).")
    client = OpenAICompatibleClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=model or settings.llm_model,
        reasoning_effort=settings.llm_reasoning_effort,
    )
    return LLMExtractor(client, prompt_version, delay)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extractor", choices=["stub", "llm"], default="stub")
    parser.add_argument("--model", help="override LLM_MODEL for this run")
    parser.add_argument("--prompt-version", default=PROMPT_VERSION)
    parser.add_argument("--delay", type=float, default=0.0, help="seconds between calls")
    args = parser.parse_args(argv)
    extractor = make_extractor(args.extractor, args.model, args.prompt_version, args.delay)
    report = score(load_cases(), load_businesses(), extractor)
    print(format_report(report))
    if report.inconclusive:
        return 2
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
