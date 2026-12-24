"""A fixed fake calendar, so the eval never depends on the database (US-18).

`calendar.json` lists each practitioner's free 30-minute blocks per local date. A service
needs as many back-to-back free blocks as its duration takes, as in the real booking module.
`tool_for(business)` gives the same shape of tool the model will call in US-19.
"""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from evals.slot_proposal.cases import SlotBusiness, load_businesses

CALENDAR_FILE = Path(__file__).with_name("calendar.json")
BLOCK = timedelta(minutes=30)


@dataclass(frozen=True)
class FreeStart:
    staff: str
    starts_at: datetime  # aware, in the business timezone


FindFreeSlots = Callable[[str, date, str | None], list[FreeStart]]


def in_band(at: time, band: str | None) -> bool:
    if band in (None, "any"):
        return True
    if band == "morning":
        return at < time(12, 0)
    if band == "afternoon":
        return time(12, 0) <= at < time(17, 0)
    return at >= time(17, 0)


class FakeCalendar:
    def __init__(
        self,
        free_blocks: dict[str, dict[str, dict[str, list[str]]]],
        businesses: dict[str, SlotBusiness],
    ) -> None:
        self._free = free_blocks  # business slug -> ISO date -> staff name -> ["HH:MM", ...]
        self._businesses = businesses

    def blocks_by_day(self, slug: str) -> dict[date, list[tuple[str, datetime]]]:
        tz = self._businesses[slug].tz
        out: dict[date, list[tuple[str, datetime]]] = {}
        for day_text, by_staff in self._free.get(slug, {}).items():
            day = date.fromisoformat(day_text)
            out[day] = [
                (staff, datetime.combine(day, time.fromisoformat(hhmm), tzinfo=tz))
                for staff, starts in by_staff.items()
                for hhmm in starts
            ]
        return out

    def free_starts(
        self, slug: str, service: str, day: date, time_of_day: str | None
    ) -> list[FreeStart]:
        business = self._businesses[slug]
        match = [s for s in business.services if s.name == service]
        if not match:
            return []
        needed = max(1, math.ceil(match[0].duration_minutes / 30))
        by_staff = self._free.get(slug, {}).get(day.isoformat(), {})
        found: list[FreeStart] = []
        for staff, starts in sorted(by_staff.items()):
            free = {
                datetime.combine(day, time.fromisoformat(hhmm), tzinfo=business.tz)
                for hhmm in starts
            }
            for start in sorted(free):
                run = all(start + i * BLOCK in free for i in range(needed))
                if run and in_band(start.time(), time_of_day):
                    found.append(FreeStart(staff, start))
        return sorted(found, key=lambda f: (f.starts_at, f.staff))

    def is_free_start(self, slug: str, service: str, staff: str, starts_at: datetime) -> bool:
        local = starts_at.astimezone(self._businesses[slug].tz)
        return FreeStart(staff, local) in self.free_starts(slug, service, local.date(), None)

    def tool_for(self, slug: str, *, after: datetime | None = None) -> FindFreeSlots:
        """find_free_slots(service, date, time_of_day) for one business only. Like the real
        tool, it never returns a start at or before `after` (when the message arrived)."""

        def find_free_slots(service: str, on: date, time_of_day: str | None) -> list[FreeStart]:
            starts = self.free_starts(slug, service, on, time_of_day)
            return [s for s in starts if after is None or s.starts_at > after]

        return find_free_slots


def load_calendar(path: Path = CALENDAR_FILE) -> FakeCalendar:
    return FakeCalendar(json.loads(path.read_text(encoding="utf-8")), load_businesses())
