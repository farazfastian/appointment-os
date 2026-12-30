"""US-19: the capped tool loop that proposes a slot. Pure code, a fake model, a fake calendar."""

import json
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.modules.booking import (
    MAX_TOOL_CALLS,
    SLOT_PROMPT_NAME,
    SLOT_PROMPT_VERSION,
    ProposalContext,
    ProposalService,
    propose_with_tools,
)
from app.shared.llm import FakeLLMClient, LLMBadResponse, LLMResponse, ToolCall, load_prompt

KARACHI = ZoneInfo("Asia/Karachi")
RECEIVED = datetime(2026, 12, 9, 5, 0, tzinfo=UTC)  # Wed 10:00 in Karachi
PROMPT = load_prompt(SLOT_PROMPT_NAME, SLOT_PROMPT_VERSION)
SERVICES = (
    ProposalService("Teeth cleaning", staff_review=False),
    ProposalService("Dental consultation", staff_review=False),
    ProposalService("Emergency appointment", staff_review=True),
)
MESSAGE = "Cleaning on Wednesday the 16th in the evening please."


def ctx(known_service: str | None = None, known_urgency: str | None = None) -> ProposalContext:
    return ProposalContext(
        business_name="Bright Smile Dental (synthetic)",
        timezone="Asia/Karachi",
        services=SERVICES,
        received_at=RECEIVED,
        known_service=known_service,
        known_urgency=known_urgency,
    )


class Calendar:
    """Free evening starts on the 17th and 18th only; records every day asked for."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, date, str | None]] = []

    def __call__(
        self, service: str, on: date, time_of_day: str | None
    ) -> list[tuple[str, datetime]]:
        self.asked.append((service, on, time_of_day))
        if on in (date(2026, 12, 17), date(2026, 12, 18)):
            return [("Dentist B", datetime.combine(on, time(17, 0), tzinfo=KARACHI))]
        return []


def call(name: str = "find_free_slots", call_id: str = "c1", **args: str) -> LLMResponse:
    arguments = json.dumps(args) if args else "{}"
    return LLMResponse(
        text="", model="fake", tool_calls=(ToolCall(id=call_id, name=name, arguments=arguments),)
    )


def search(
    from_date: str = "2026-12-16", to_date: str = "2026-12-18", call_id: str = "c1"
) -> LLMResponse:
    return call(
        call_id=call_id,
        service="Teeth cleaning",
        from_date=from_date,
        to_date=to_date,
        time_of_day="evening",
    )


def answer(
    day: str = "2026-12-17",
    start: str = "17:00",
    *,
    route: str = "propose",
    injection: bool = False,
    practitioner: str = "Dentist B",
) -> str:
    return json.dumps(
        {
            "route": route,
            "service": "Teeth cleaning",
            "practitioner": practitioner,
            "date": day,
            "start": start,
            "injection_suspected": injection,
        }
    )


@pytest.mark.parametrize(
    ("known_service", "known_urgency"),
    [(None, "urgent"), ("Emergency appointment", "soon")],
)
def test_gate_routes_urgent_and_staff_review_without_a_model_call(
    known_service: str | None, known_urgency: str
) -> None:
    fake = FakeLLMClient([])
    result = propose_with_tools(
        fake, PROMPT, ctx(known_service, known_urgency), MESSAGE, Calendar()
    )
    assert result.outcome == "routed_to_staff"
    assert result.starts_at is None
    assert fake.requests == []


def test_tool_results_go_back_to_the_model_and_its_choice_is_kept() -> None:
    fake = FakeLLMClient([search(), answer()])
    calendar = Calendar()

    result = propose_with_tools(fake, PROMPT, ctx(), MESSAGE, calendar)

    assert [day for _, day, _ in calendar.asked] == [
        date(2026, 12, 16),
        date(2026, 12, 17),
        date(2026, 12, 18),
    ]
    assert {band for _, _, band in calendar.asked} == {"evening"}
    assert result.outcome == "proposed"
    assert (result.service, result.practitioner) == ("Teeth cleaning", "Dentist B")
    assert result.starts_at == datetime(2026, 12, 17, 17, 0, tzinfo=KARACHI)
    assert result.tool_calls == 1
    second = fake.requests[1]
    assert second.history[-1]["role"] == "tool"
    days = json.loads(second.history[-1]["content"])
    assert days[0] == {"date": "2026-12-16", "weekday": "Wed", "free": []}
    assert days[1]["free"] == [{"practitioner": "Dentist B", "start": "17:00"}]


def test_the_tool_offers_only_bookable_services_and_the_request_has_the_calendar() -> None:
    fake = FakeLLMClient([answer(route="staff")])
    propose_with_tools(fake, PROMPT, ctx(known_service="Teeth cleaning"), MESSAGE, Calendar())

    request = fake.requests[0]
    (tool,) = request.tools
    services = tool["function"]["parameters"]["properties"]["service"]["enum"]
    assert services == ["Teeth cleaning", "Dental consultation"]
    assert "Wed 2026-12-16 (next week)" in request.user
    assert "Known service: Teeth cleaning" in request.user
    assert "<customer_message>" in request.user


def test_a_range_longer_than_a_week_is_cut_to_seven_days() -> None:
    fake = FakeLLMClient([search("2026-12-10", "2026-12-30"), answer()])
    calendar = Calendar()
    propose_with_tools(fake, PROMPT, ctx(), MESSAGE, calendar)
    assert len(calendar.asked) == 7


@pytest.mark.parametrize(
    "final",
    [
        answer("2026-12-16", "17:00"),  # the tool said the 16th was full
        answer(practitioner="Dentist A"),  # nobody offered Dentist A
        answer("2026-12-17", "17:15"),  # not a start the tool returned
    ],
)
def test_a_slot_the_tool_did_not_return_is_dropped(final: str) -> None:
    fake = FakeLLMClient([search(), final])
    result = propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert result.outcome == "no_valid_proposal"
    assert result.starts_at is None


def test_a_slot_proposed_without_any_tool_call_is_dropped() -> None:
    fake = FakeLLMClient([answer()])
    result = propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert result.outcome == "no_valid_proposal"


def test_the_model_can_route_to_staff_and_flag_injection() -> None:
    fake = FakeLLMClient([answer(route="staff", injection=True)])
    result = propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert result.outcome == "routed_to_staff"
    assert result.injection_suspected is True


def test_injection_flag_is_kept_on_a_valid_proposal() -> None:
    fake = FakeLLMClient([search(), answer(injection=True)])
    result = propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert (result.outcome, result.injection_suspected) == ("proposed", True)


def test_more_than_the_allowed_tool_calls_stops_the_attempt() -> None:
    calls = [search(call_id=f"c{i}") for i in range(MAX_TOOL_CALLS + 1)]
    fake = FakeLLMClient([*calls, answer()])
    with pytest.raises(LLMBadResponse) as error:
        propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert error.value.detail == "tool_cap"
    assert len(fake.requests) == MAX_TOOL_CALLS + 1


def test_an_unknown_tool_stops_the_attempt() -> None:
    fake = FakeLLMClient([call("book_slot", service="Teeth cleaning")])
    with pytest.raises(LLMBadResponse) as error:
        propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert error.value.detail == "unknown_tool"


@pytest.mark.parametrize(
    "args",
    [
        {"service": "Emergency appointment", "from_date": "2026-12-16", "to_date": "2026-12-16"},
        {"service": "Teeth cleaning", "from_date": "16th", "to_date": "2026-12-16"},
        {"service": "Teeth cleaning", "from_date": "2026-12-18", "to_date": "2026-12-16"},
    ],
)
def test_bad_tool_arguments_stop_the_attempt(args: dict[str, str]) -> None:
    fake = FakeLLMClient([call(time_of_day="evening", **args)])
    with pytest.raises(LLMBadResponse) as error:
        propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert error.value.detail == "bad_tool_arguments"


def test_a_final_answer_that_is_not_json_is_invalid_output() -> None:
    fake = FakeLLMClient([search(), "Dentist B on the 17th at 5pm"])
    with pytest.raises(LLMBadResponse) as error:
        propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert error.value.detail == "invalid_output"


def test_a_json_answer_inside_a_code_fence_is_accepted() -> None:
    fake = FakeLLMClient([search(), f"```json\n{answer()}\n```"])
    result = propose_with_tools(fake, PROMPT, ctx(), MESSAGE, Calendar())
    assert result.outcome == "proposed"
