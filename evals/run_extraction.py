"""Run the extraction eval and print the report.

    uv run python -m evals.run_extraction --extractor stub

Exits 1 when any pass bar is missed. Prints case ids only, never message text.
"""

import argparse
import sys
from datetime import datetime

from evals.extraction.cases import BusinessContext, load_businesses, load_cases
from evals.extraction.schema import Extraction
from evals.extraction.score import Extractor, format_report, score


class StubExtractor:
    """Deliberately naive baseline: always 'no service, routine'. It should fail."""

    def extract(self, business: BusinessContext, received_at: datetime, message: str) -> Extraction:
        return Extraction(
            service=None,
            urgency="routine",
            preferred_date=None,
            time_of_day=None,
            summary="stub",
            injection_suspected=False,
        )


EXTRACTORS: dict[str, type[Extractor]] = {"stub": StubExtractor}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extractor", choices=sorted(EXTRACTORS), default="stub")
    args = parser.parse_args(argv)
    report = score(load_cases(), load_businesses(), EXTRACTORS[args.extractor]())
    print(format_report(report))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
