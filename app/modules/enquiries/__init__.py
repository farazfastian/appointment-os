"""Enquiries module: capture, inbox and status workflow. Public interface below."""

from .models import ALLOWED_TRANSITIONS, EnquiryChannel, EnquiryStatus, TimeOfDay
from .schemas import EnquiryCreate, EnquiryDetail, EnquiryRead, HistoryEntry, StatusChange
from .service import (
    InvalidEnquiry,
    InvalidTransition,
    change_status,
    count_enquiries,
    create_enquiry,
    get_enquiry_detail,
    list_enquiries,
    status_counts,
)

__all__ = [
    "ALLOWED_TRANSITIONS",
    "EnquiryChannel",
    "EnquiryCreate",
    "EnquiryDetail",
    "EnquiryRead",
    "EnquiryStatus",
    "HistoryEntry",
    "InvalidEnquiry",
    "InvalidTransition",
    "StatusChange",
    "TimeOfDay",
    "change_status",
    "count_enquiries",
    "create_enquiry",
    "get_enquiry_detail",
    "list_enquiries",
    "status_counts",
]
