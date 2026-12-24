"""Run the slot-proposal eval and print the report (US-18).

    uv run python -m evals.run_slot_proposal --proposer stub

The `llm` proposer (the app's prompt and tool loop) arrives with US-19. Exits 1 when a pass
bar is missed, and 2 when over 20% of calls failed. Prints case ids and values only.
"""

import argparse
import sys
from datetime import datetime

from evals.slot_proposal.calendar import FindFreeSlots, load_calendar
from evals.slot_proposal.cases import SlotBusiness, load_businesses, load_cases
from evals.slot_proposal.schema import Known, Proposal
from evals.slot_proposal.score import Proposer, format_report, score


class StubProposer:
    """Deliberately naive baseline: the first free slot on the day the message arrived,
    for the known service or the first one, never routing to staff. It should fail."""

    def propose(
        self,
        business: SlotBusiness,
        received_at: datetime,
        message: str,
        known: Known,
        find_free_slots: FindFreeSlots,
    ) -> Proposal:
        service = known.service or business.services[0].name
        day = received_at.astimezone(business.tz).date()
        starts = find_free_slots(service, day, None)
        if not starts:
            return Proposal(route="staff")
        return Proposal(
            route="propose", service=service, staff=starts[0].staff, starts_at=starts[0].starts_at
        )


PROPOSERS: dict[str, type[Proposer]] = {"stub": StubProposer}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposer", choices=sorted(PROPOSERS), default="stub")
    args = parser.parse_args(argv)
    report = score(load_cases(), load_businesses(), load_calendar(), PROPOSERS[args.proposer]())
    print(format_report(report))
    if report.inconclusive:
        return 2
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
