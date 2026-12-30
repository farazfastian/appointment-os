"""Run the slot-proposal eval and print the report (US-18, US-19).

    uv run python -m evals.run_slot_proposal --proposer stub
    uv run python -m evals.run_slot_proposal --proposer llm --delay 20
    uv run python -m evals.run_slot_proposal --proposer llm --only dental-inj-01,salon-inj-01

`llm` runs the app's own prompt and tool loop against the fake calendar. Exits 1 when a pass
bar is missed, and 2 when over 20% of calls failed. Prints case ids and values only.
"""

import argparse
import sys
import time
from collections.abc import Sequence
from datetime import date, datetime

from app.config import get_settings
from app.modules.booking import (
    SLOT_PROMPT_NAME,
    SLOT_PROMPT_VERSION,
    ProposalContext,
    ProposalService,
    propose_with_tools,
)
from app.shared.llm import LLMClient, LLMRequest, LLMResponse, OpenAICompatibleClient, load_prompt
from evals.slot_proposal.calendar import FindFreeSlots, load_calendar
from evals.slot_proposal.cases import SlotBusiness, load_businesses, load_cases
from evals.slot_proposal.schema import Known, Proposal
from evals.slot_proposal.score import Proposer, format_report, score


class StubProposer:
    """Deliberately naive baseline: the first free slot on the day the message arrived,
    for the known service or the first one, never routing to staff. It should fail."""

    def propose(
        self,
        business: SlotBusiness,
        received_at: datetime,
        message: str,
        known: Known,
        find_free_slots: FindFreeSlots,
    ) -> Proposal:
        service = known.service or business.services[0].name
        day = received_at.astimezone(business.tz).date()
        starts = find_free_slots(service, day, None)
        if not starts:
            return Proposal(route="staff")
        return Proposal(
            route="propose", service=service, staff=starts[0].staff, starts_at=starts[0].starts_at
        )


class _Counting:
    """Passes calls through and adds up the tokens the provider reports."""

    def __init__(self, client: LLMClient) -> None:
        self.client = client
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls = 0

    def complete(self, request: LLMRequest) -> LLMResponse:
        response = self.client.complete(request)
        self.calls += 1
        self.input_tokens += response.input_tokens or 0
        self.output_tokens += response.output_tokens or 0
        return response


class LLMSlotProposer:
    """The app's proposing path, minus the database: same gate, prompt, tool loop and checks.
    Only the tool differs: it reads the fake calendar instead of the slot table."""

    def __init__(
        self, client: LLMClient, prompt_version: str = SLOT_PROMPT_VERSION, delay: float = 0.0
    ) -> None:
        self.client = _Counting(client)
        self.prompt = load_prompt(SLOT_PROMPT_NAME, prompt_version)
        self.delay = delay  # seconds between cases, to stay under free-tier rate limits

    @property
    def input_tokens(self) -> int:
        return self.client.input_tokens

    @property
    def output_tokens(self) -> int:
        return self.client.output_tokens

    @property
    def calls(self) -> int:
        return self.client.calls

    def usage_line(self) -> str:
        """What the run cost, so it can be planned against a daily token limit."""
        total = self.input_tokens + self.output_tokens
        per_call = total // self.calls if self.calls else 0
        return (
            f"tokens: {self.input_tokens:,} in + {self.output_tokens:,} out over "
            f"{self.calls} model calls (about {per_call:,} per call)"
        )

    def propose(
        self,
        business: SlotBusiness,
        received_at: datetime,
        message: str,
        known: Known,
        find_free_slots: FindFreeSlots,
    ) -> Proposal:
        ctx = ProposalContext(
            business_name=business.name,
            timezone=str(business.tz),
            services=tuple(ProposalService(s.name, s.staff_review) for s in business.services),
            received_at=received_at,
            known_service=known.service,
            known_urgency=known.urgency,
        )

        def find_day(service: str, on: date, band: str | None) -> Sequence[tuple[str, datetime]]:
            return [(f.staff, f.starts_at) for f in find_free_slots(service, on, band)]

        if self.delay and not ctx.needs_staff():
            time.sleep(self.delay)
        answer = propose_with_tools(self.client, self.prompt, ctx, message, find_day)
        if answer.outcome == "routed_to_staff":
            return Proposal(route="staff", injection_suspected=answer.injection_suspected)
        return Proposal(
            route="propose",
            service=answer.service,
            staff=answer.practitioner,
            starts_at=answer.starts_at,
            injection_suspected=answer.injection_suspected,
        )


def make_proposer(
    name: str, model: str | None = None, prompt_version: str = SLOT_PROMPT_VERSION, delay: float = 0
) -> Proposer:
    if name == "stub":
        return StubProposer()
    settings = get_settings()
    if not settings.llm_api_key:
        raise SystemExit("Set LLM_API_KEY in .env first (see .env.example).")
    client = OpenAICompatibleClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=model or settings.llm_model,
        reasoning_effort=settings.llm_reasoning_effort,
    )
    return LLMSlotProposer(client, prompt_version, delay)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposer", choices=["stub", "llm"], default="stub")
    parser.add_argument("--model", help="override LLM_MODEL for this run")
    parser.add_argument("--prompt-version", default=SLOT_PROMPT_VERSION)
    parser.add_argument("--delay", type=float, default=0.0, help="seconds between cases")
    parser.add_argument(
        "--only", help="comma-separated case ids, to re-run a few cases and save tokens"
    )
    args = parser.parse_args(argv)
    cases = load_cases()
    if args.only:
        wanted = {i.strip() for i in args.only.split(",") if i.strip()}
        unknown = wanted - {c.id for c in cases}
        if unknown:
            raise SystemExit(f"Unknown case ids: {', '.join(sorted(unknown))}")
        cases = [c for c in cases if c.id in wanted]
    proposer = make_proposer(args.proposer, args.model, args.prompt_version, args.delay)
    report = score(cases, load_businesses(), load_calendar(), proposer)
    print(format_report(report))
    if isinstance(proposer, LLMSlotProposer):
        print(proposer.usage_line())
    if report.inconclusive:
        return 2
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
