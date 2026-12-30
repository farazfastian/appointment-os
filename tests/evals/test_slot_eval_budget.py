"""Keep real-model slot eval runs within a free-tier daily token budget (US-19 follow-up)."""

import json
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.modules.booking import (
    SLOT_PROMPT_NAME,
    SLOT_PROMPT_VERSION,
    ProposalContext,
    ProposalService,
    propose_with_tools,
)
from app.modules.booking.proposer import MAX_STARTS_PER_DAY
from app.shared.llm import FakeLLMClient, LLMResponse, ToolCall, load_prompt
from evals.run_slot_proposal import LLMSlotProposer, main
from evals.slot_proposal.calendar import load_calendar
from evals.slot_proposal.cases import load_businesses, load_cases

KARACHI = ZoneInfo("Asia/Karachi")


def test_only_runs_the_named_cases(capsys: pytest.CaptureFixture[str]) -> None:
    main(["--proposer", "stub", "--only", "dental-en-01,salon-en-01"])
    out = capsys.readouterr().out
    assert "0/2" in out  # match counted over the 2 named cases only
    assert "dental-en-02" not in out


def test_only_with_an_unknown_case_stops() -> None:
    with pytest.raises(SystemExit):
        main(["--proposer", "stub", "--only", "no-such-case"])


def test_llm_proposer_counts_tokens_and_the_report_shows_them() -> None:
    case = next(c for c in load_cases() if c.id == "dental-en-01")
    business = load_businesses()[case.business]
    call = ToolCall(
        id="c1",
        name="find_free_slots",
        arguments=json.dumps(
            {
                "service": "Teeth cleaning",
                "from_date": "2026-12-12",
                "to_date": "2026-12-12",
                "time_of_day": "morning",
            }
        ),
    )
    fake = FakeLLMClient(
        [
            LLMResponse(
                text="", model="m", input_tokens=1000, output_tokens=50, tool_calls=(call,)
            ),
            LLMResponse(text='{"route": "staff"}', model="m", input_tokens=1500, output_tokens=70),
        ]
    )
    proposer = LLMSlotProposer(fake)
    proposer.propose(
        business,
        case.received_at,
        case.message,
        case.known,
        load_calendar().tool_for(case.business, after=case.received_at),
    )
    assert (proposer.input_tokens, proposer.output_tokens, proposer.calls) == (2500, 120, 2)
    assert "tokens: 2,500 in + 120 out over 2 model calls" in proposer.usage_line()


def test_tool_results_list_only_a_few_starts_per_day() -> None:
    def busy_day(service: str, on: date, band: str | None) -> list[tuple[str, datetime]]:
        start = datetime.combine(on, time(9, 0), tzinfo=KARACHI)
        return [("Dentist A", start + timedelta(minutes=30 * i)) for i in range(16)]

    call = ToolCall(
        id="c1",
        name="find_free_slots",
        arguments=json.dumps(
            {
                "service": "Teeth cleaning",
                "from_date": "2026-12-10",
                "to_date": "2026-12-10",
                "time_of_day": "any",
            }
        ),
    )
    fake = FakeLLMClient(
        [LLMResponse(text="", model="m", tool_calls=(call,)), '{"route": "staff"}']
    )
    ctx = ProposalContext(
        business_name="Bright Smile Dental (synthetic)",
        timezone="Asia/Karachi",
        services=(ProposalService("Teeth cleaning", staff_review=False),),
        received_at=datetime(2026, 12, 9, 5, 0, tzinfo=UTC),
    )
    prompt = load_prompt(SLOT_PROMPT_NAME, SLOT_PROMPT_VERSION)
    propose_with_tools(fake, prompt, ctx, "Cleaning tomorrow please.", busy_day)

    days = json.loads(fake.requests[1].history[-1]["content"])
    assert len(days[0]["free"]) == MAX_STARTS_PER_DAY <= 4
