"""Versioned prompts: `prompts/<name>/<version>.md`. A changed prompt is a new version file."""

from dataclasses import dataclass
from pathlib import Path

PROMPTS_DIR = Path(__file__).with_name("prompts")


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str


def load_prompt(name: str, version: str, *, root: Path = PROMPTS_DIR) -> Prompt:
    path = root / name / f"{version}.md"
    return Prompt(name=name, version=version, text=path.read_text(encoding="utf-8").strip())
