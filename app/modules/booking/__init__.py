"""Booking module: practitioners' slots and appointments (Phase 2). Public interface below."""

from .proposals import AIProposalFailed, latest_proposal_for_enquiry, propose_slot
from .proposer import (
    MAX_TOOL_CALLS,
    SLOT_PROMPT_NAME,
    SLOT_PROMPT_VERSION,
    ProposalContext,
    ProposalService,
    SlotAnswer,
    propose_with_tools,
)
from .schemas import (
    AppointmentRead,
    FreeSlot,
    SlotProposalRead,
    SlotProposalResult,
    TimeOfDayFilter,
)
from .service import (
    InvalidBooking,
    SlotTaken,
    appointment_for_enquiry,
    book_slot,
    find_free_slots,
    generate_slots,
    has_slots,
)

__all__ = [
    "MAX_TOOL_CALLS",
    "SLOT_PROMPT_NAME",
    "SLOT_PROMPT_VERSION",
    "AIProposalFailed",
    "AppointmentRead",
    "FreeSlot",
    "InvalidBooking",
    "ProposalContext",
    "ProposalService",
    "SlotAnswer",
    "SlotProposalRead",
    "SlotProposalResult",
    "SlotTaken",
    "TimeOfDayFilter",
    "appointment_for_enquiry",
    "book_slot",
    "find_free_slots",
    "generate_slots",
    "has_slots",
    "latest_proposal_for_enquiry",
    "propose_slot",
    "propose_with_tools",
]
