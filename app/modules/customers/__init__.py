"""Customers module: people who contact a business. Public interface below."""

from .schemas import CustomerMatch, CustomerRead
from .service import find_or_create_customer, get_customers

__all__ = ["CustomerMatch", "CustomerRead", "find_or_create_customer", "get_customers"]
