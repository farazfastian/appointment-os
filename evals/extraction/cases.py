"""Load the labelled cases and the business context the AI is allowed to see."""

import json
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from evals.extraction.schema import EvalCase

ROOT = Path(__file__).resolve().parents[2]
CASES_FILE = Path(__file__).with_name("cases.jsonl")
BUSINESSES_FILE = ROOT / "data" / "sample_businesses.json"


@dataclass(frozen=True)
class BusinessContext:
    """Only what the extractor needs: no customers, no contact details."""

    slug: str
    name: str
    tz: ZoneInfo
    services: tuple[str, ...]


def load_businesses(path: Path = BUSINESSES_FILE) -> dict[str, BusinessContext]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        b["slug"]: BusinessContext(
            slug=b["slug"],
            name=b["name"],
            tz=ZoneInfo(b["timezone"]),
            services=tuple(s["name"] for s in b["services"]),
        )
        for b in raw
    }


def load_cases(path: Path = CASES_FILE) -> list[EvalCase]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [EvalCase.model_validate_json(line) for line in lines if line.strip()]
