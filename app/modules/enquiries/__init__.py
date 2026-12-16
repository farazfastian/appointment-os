"""Enquiries module: capture, inbox, status workflow and AI suggestions. Public interface below."""

from .extraction import (
    PROMPT_NAME,
    PROMPT_VERSION,
    Extraction,
    ExtractionContext,
    build_request,
    parse_extraction,
)
from .models import ALLOWED_TRANSITIONS, EnquiryChannel, EnquiryStatus, TimeOfDay
from .schemas import (
    BookingRequest,
    EnquiryCreate,
    EnquiryDetail,
    EnquiryRead,
    HistoryEntry,
    StatusChange,
    SuggestionDecision,
    SuggestionRead,
    SuggestRequest,
)
from .service import (
    InvalidEnquiry,
    InvalidTransition,
    book_enquiry,
    change_status,
    count_enquiries,
    create_enquiry,
    get_enquiry_detail,
    list_enquiries,
    status_counts,
)
from .suggestions import (
    AISuggestionFailed,
    SuggestionAlreadyDecided,
    decide_suggestion,
    suggest_fields,
)

__all__ = [
    "ALLOWED_TRANSITIONS",
    "PROMPT_NAME",
    "PROMPT_VERSION",
    "AISuggestionFailed",
    "BookingRequest",
    "EnquiryChannel",
    "EnquiryCreate",
    "EnquiryDetail",
    "EnquiryRead",
    "EnquiryStatus",
    "Extraction",
    "ExtractionContext",
    "HistoryEntry",
    "InvalidEnquiry",
    "InvalidTransition",
    "StatusChange",
    "SuggestRequest",
    "SuggestionAlreadyDecided",
    "SuggestionDecision",
    "SuggestionRead",
    "TimeOfDay",
    "book_enquiry",
    "build_request",
    "change_status",
    "count_enquiries",
    "create_enquiry",
    "decide_suggestion",
    "get_enquiry_detail",
    "list_enquiries",
    "parse_extraction",
    "status_counts",
    "suggest_fields",
]
