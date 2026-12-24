"""Load the labelled cases and what each business looks like to the proposer."""

import json
from dataclasses import dataclass
from datetime import date, time
from pathlib import Path
from zoneinfo import ZoneInfo

from evals.slot_proposal.schema import SlotCase

ROOT = Path(__file__).resolve().parents[2]
CASES_FILE = Path(__file__).with_name("cases.jsonl")
BUSINESSES_FILE = ROOT / "data" / "sample_businesses.json"
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


@dataclass(frozen=True)
class SlotService:
    name: str
    duration_minutes: int
    staff_review: bool


@dataclass(frozen=True)
class SlotBusiness:
    """Only what the proposer needs: no customers, no contact details."""

    slug: str
    name: str
    tz: ZoneInfo
    services: tuple[SlotService, ...]
    opening_hours: dict[str, list[str] | None]

    def service(self, name: str) -> SlotService:
        return next(s for s in self.services if s.name == name)

    def hours(self, day: date) -> tuple[time, time] | None:
        hours = self.opening_hours.get(WEEKDAYS[day.weekday()])
        return (time.fromisoformat(hours[0]), time.fromisoformat(hours[1])) if hours else None


def load_businesses(path: Path = BUSINESSES_FILE) -> dict[str, SlotBusiness]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        b["slug"]: SlotBusiness(
            slug=b["slug"],
            name=b["name"],
            tz=ZoneInfo(b["timezone"]),
            services=tuple(
                SlotService(s["name"], s["duration_minutes"], s.get("requires_staff_review", False))
                for s in b["services"]
            ),
            opening_hours=b["opening_hours"],
        )
        for b in raw
    }


def load_cases(path: Path = CASES_FILE) -> list[SlotCase]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [SlotCase.model_validate_json(line) for line in lines if line.strip()]
