"""US-15b: the request carries a small calendar, so the model looks dates up instead of counting."""

from datetime import UTC, datetime

from app.modules.enquiries import ExtractionContext, build_request
from app.shared.llm import Prompt

PROMPT = Prompt(name="enquiry_extraction", version="v3", text="SYSTEM RULES")


def ctx(received_at: datetime) -> ExtractionContext:
    return ExtractionContext(
        business_name="Bright Smile Dental (synthetic)",
        timezone="Asia/Karachi",
        services=("Teeth cleaning",),
        received_at=received_at,
    )


def test_request_lists_the_next_three_weeks_with_weekdays_and_week_labels() -> None:
    wednesday = datetime(2026, 12, 9, 5, 0, tzinfo=UTC)  # 10:00 Wednesday in Karachi

    user = build_request(PROMPT, ctx(wednesday), "kal?").user

    assert "Wed 2026-12-09 (today, this week)" in user
    assert "Thu 2026-12-10 (this week)" in user
    assert "Sun 2026-12-13 (this week)" in user
    assert "Mon 2026-12-14 (next week)" in user
    assert "Mon 2026-12-21 (week after next)" in user
    assert "Tue 2026-12-29" in user
    assert "Wed 2026-12-30" not in user


def test_calendar_uses_the_business_timezone_date() -> None:
    late_saturday_utc = datetime(2026, 12, 12, 20, 0, tzinfo=UTC)  # 01:00 Sunday in Karachi

    user = build_request(PROMPT, ctx(late_saturday_utc), "next Thursday").user

    assert "Sun 2026-12-13 (today, this week)" in user
    assert "Thu 2026-12-17 (next week)" in user
