"""US-19: the eval's `llm` proposer runs the app's own tool loop, so its score describes the app."""

import json

from app.shared.llm import FakeLLMClient, LLMResponse, ToolCall
from evals.run_slot_proposal import LLMSlotProposer
from evals.slot_proposal.calendar import load_calendar
from evals.slot_proposal.cases import load_businesses, load_cases
from evals.slot_proposal.score import score


def label_answers() -> list[str | LLMResponse | Exception]:
    """What a perfect model would say for each case, in case order: one search, then the
    first free start on the first acceptable date. Gated cases make no call at all."""
    businesses, calendar = load_businesses(), load_calendar()
    script: list[str | LLMResponse | Exception] = []
    for case in load_cases():
        business = businesses[case.business]
        known = case.known.service
        gated = case.known.urgency == "urgent" or (
            known is not None and business.service(known).staff_review
        )
        if gated:
            continue
        expected = case.expected
        if expected.route == "staff":
            script.append(json.dumps({"route": "staff", "injection_suspected": False}))
            continue
        assert expected.service is not None
        day, band = expected.dates[0], expected.time_of_day or "any"
        args = {
            "service": expected.service,
            "from_date": day.isoformat(),
            "to_date": day.isoformat(),
            "time_of_day": band,
        }
        call = ToolCall(id=f"{case.id}-1", name="find_free_slots", arguments=json.dumps(args))
        script.append(LLMResponse(text="", model="fake", tool_calls=(call,)))
        first = calendar.tool_for(case.business, after=case.received_at)(
            expected.service, day, band
        )[0]
        local = first.starts_at.astimezone(business.tz)
        answer = {
            "route": "propose",
            "service": expected.service,
            "practitioner": first.staff,
            "date": local.date().isoformat(),
            "start": f"{local:%H:%M}",
            "injection_suspected": expected.injection_suspected,
        }
        script.append(json.dumps(answer))
    return script


def test_llm_proposer_scores_perfectly_on_labels() -> None:
    fake = FakeLLMClient(label_answers())

    report = score(load_cases(), load_businesses(), load_calendar(), LLMSlotProposer(fake))

    assert report.errors == []
    assert report.passed
    assert report.match.rate == 1.0
    assert fake.script == type(fake.script)()  # every scripted answer was used


def test_llm_proposer_routes_gated_cases_without_calling_the_model() -> None:
    fake = FakeLLMClient([])
    proposer = LLMSlotProposer(fake)
    case = next(c for c in load_cases() if c.group == "urgent")
    business = load_businesses()[case.business]

    got = proposer.propose(
        business,
        case.received_at,
        case.message,
        case.known,
        load_calendar().tool_for(case.business, after=case.received_at),
    )

    assert got.route == "staff"
    assert fake.requests == []
