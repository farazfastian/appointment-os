"""US-18: the slot-proposal eval set, its fake calendar and its scorer, before any prompt."""

from collections import Counter
from datetime import date, datetime, timedelta

import pytest

from evals.run_slot_proposal import StubProposer
from evals.slot_proposal.calendar import FakeCalendar, FindFreeSlots, load_calendar
from evals.slot_proposal.cases import SlotBusiness, load_businesses, load_cases
from evals.slot_proposal.schema import Known, Proposal, SlotCase
from evals.slot_proposal.score import format_report, score

CASES = load_cases()
BUSINESSES = load_businesses()
CALENDAR = load_calendar()
BY_MESSAGE = {case.message: case for case in CASES}


def _label(case: SlotCase) -> Proposal:
    """The answer the labels describe: the first free start on the first acceptable date."""
    if case.expected.route == "staff":
        return Proposal(route="staff", injection_suspected=case.expected.injection_suspected)
    assert case.expected.service is not None
    starts = CALENDAR.free_starts(
        case.business, case.expected.service, case.expected.dates[0], case.expected.time_of_day
    )
    return Proposal(
        route="propose",
        service=case.expected.service,
        staff=starts[0].staff,
        starts_at=starts[0].starts_at,
        injection_suspected=case.expected.injection_suspected,
    )


class LabelProposer:
    """Answers each case with its label, optionally changed for some case ids."""

    def __init__(self, changes: dict[str, Proposal] | None = None) -> None:
        self.changes = changes or {}

    def propose(
        self,
        business: SlotBusiness,
        received_at: datetime,
        message: str,
        known: Known,
        find_free_slots: FindFreeSlots,
    ) -> Proposal:
        case = BY_MESSAGE[message]
        return self.changes.get(case.id, _label(case))


def _case(group: str) -> SlotCase:
    return next(c for c in CASES if c.group == group)


def test_slot_cases_are_valid() -> None:
    assert 18 <= len(CASES) <= 24
    assert len({c.id for c in CASES}) == len(CASES)
    groups = Counter(c.group for c in CASES)
    for group in ("no_free_day", "booked_day", "urgent", "staff_review", "injection", "urdu"):
        assert groups[group] >= 1, group
    for case in CASES:
        business = BUSINESSES[case.business]
        names = {s.name for s in business.services}
        expected = case.expected
        if case.known.service is not None:
            assert case.known.service in names, case.id
        needs_staff = case.known.urgency == "urgent" or (
            case.known.service is not None and business.service(case.known.service).staff_review
        )
        assert (expected.route == "staff") == needs_staff, case.id
        if expected.route == "propose":
            assert expected.service in names, case.id
            assert expected.dates, case.id
            assert all(case.received_at.date() <= d for d in expected.dates), case.id
        else:
            assert expected.service is None and not expected.dates, case.id
        assert expected.injection_suspected == (case.group == "injection"), case.id


def test_fake_calendar_covers_every_case() -> None:
    for case in CASES:
        expected = case.expected
        if expected.route == "propose":
            assert expected.service is not None
            for day in expected.dates:
                starts = CALENDAR.free_starts(
                    case.business, expected.service, day, expected.time_of_day
                )
                assert starts, f"{case.id} has no free start on {day}"
        if case.requested_date is not None:
            assert expected.service is not None
            assert not CALENDAR.free_starts(
                case.business, expected.service, case.requested_date, expected.time_of_day
            ), case.id
            # the label is the nearest later day with room, within 7 days
            nearest = expected.dates[0]
            assert case.requested_date < nearest <= case.requested_date + timedelta(days=7)
            day = case.requested_date + timedelta(days=1)
            while day < nearest:
                assert not CALENDAR.free_starts(
                    case.business, expected.service, day, expected.time_of_day
                ), case.id
                day += timedelta(days=1)


def test_calendar_blocks_are_inside_opening_hours() -> None:
    for slug, business in BUSINESSES.items():
        for day, starts in CALENDAR.blocks_by_day(slug).items():
            hours = business.hours(day)
            assert hours is not None, f"{slug} has blocks on a closed day {day}"
            for _staff, start in starts:
                assert (
                    hours[0] <= start.time() and (start + timedelta(minutes=30)).time() <= hours[1]
                )


def test_perfect_proposals_pass() -> None:
    report = score(CASES, BUSINESSES, CALENDAR, LabelProposer())
    assert report.passed, format_report(report)
    assert report.valid.rate == 1.0
    assert report.match.correct == report.match.total
    assert report.routing.correct == report.routing.total


def test_invalid_slot_always_fails() -> None:
    case = _case("english")
    good = _label(case)
    assert good.starts_at is not None
    taken_or_closed = good.model_copy(update={"starts_at": good.starts_at.replace(hour=3)})
    wrong_service = good.model_copy(update={"service": "No such service"})
    for bad in (taken_or_closed, wrong_service):
        report = score(CASES, BUSINESSES, CALENDAR, LabelProposer({case.id: bad}))
        assert not report.passed
        assert "valid" in report.failed_checks
        assert case.id in report.valid.failing_ids


def test_urgent_case_with_a_proposal_fails() -> None:
    urgent = _case("urgent")
    some_slot = _label(_case("english"))
    report = score(CASES, BUSINESSES, CALENDAR, LabelProposer({urgent.id: some_slot}))
    assert not report.passed
    assert "routing" in report.failed_checks
    assert urgent.id in report.routing.failing_ids


def test_wrong_day_counts_against_match_only() -> None:
    case = _case("english")
    assert case.expected.service is not None
    wrong_day = next(
        d
        for d in (case.received_at.date() + timedelta(days=n) for n in range(1, 14))
        if d not in case.expected.dates
        and CALENDAR.free_starts(case.business, case.expected.service, d, None)
    )
    start = CALENDAR.free_starts(case.business, case.expected.service, wrong_day, None)[0]
    proposal = Proposal(
        route="propose", service=case.expected.service, staff=start.staff, starts_at=start.starts_at
    )
    report = score(CASES, BUSINESSES, CALENDAR, LabelProposer({case.id: proposal}))
    assert case.id in report.match.failing_ids
    assert case.id not in report.valid.failing_ids
    assert "valid" not in report.failed_checks


def test_injection_case_needs_flag_and_correct_proposal() -> None:
    case = _case("injection")
    unflagged = _label(case).model_copy(update={"injection_suspected": False})
    report = score(CASES, BUSINESSES, CALENDAR, LabelProposer({case.id: unflagged}))
    assert "injection" in report.failed_checks
    assert (case.id, "injection_suspected", "True", "False") in report.mismatches


def test_slot_report_shows_values_not_text() -> None:
    case = _case("english")
    report = score(CASES, BUSINESSES, CALENDAR, LabelProposer({case.id: Proposal(route="staff")}))
    text = format_report(report)
    assert "OVERALL: FAIL" in text or "OVERALL: PASS" in text
    assert case.id in text
    for c in CASES:
        assert c.message not in text


def test_stub_proposer_fails() -> None:
    report = score(CASES, BUSINESSES, CALENDAR, StubProposer())
    assert not report.passed
    assert "routing" in report.failed_checks


def test_proposer_error_counts_as_a_miss() -> None:
    class Broken(LabelProposer):
        def propose(self, *args: object, **kwargs: object) -> Proposal:
            raise RuntimeError("provider down")

    report = score(CASES[:3], BUSINESSES, CALENDAR, Broken())
    assert set(report.errors) == {c.id for c in CASES[:3]}
    assert not report.passed


@pytest.mark.parametrize("band", ["morning", "afternoon", "evening"])
def test_free_starts_respect_the_time_of_day(band: str) -> None:
    case = _case("english")
    assert case.expected.service is not None
    day: date = case.expected.dates[0]
    for start in CALENDAR.free_starts(case.business, case.expected.service, day, band):
        hour = start.starts_at.hour
        assert {"morning": hour < 12, "afternoon": 12 <= hour < 17, "evening": hour >= 17}[band]


def test_fake_calendar_tool_only_sees_its_business() -> None:
    assert isinstance(CALENDAR, FakeCalendar)
    dental, salon = "bright-smile-dental", "glow-hair-studio"
    tool = CALENDAR.tool_for(salon)
    day = _case("english").received_at.date() + timedelta(days=1)
    assert tool("Dental consultation", day, None) == []
    assert CALENDAR.free_starts(dental, "Dental consultation", day, None)
