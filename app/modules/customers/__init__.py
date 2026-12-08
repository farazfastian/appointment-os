"""Customers module: people who contact a business. Public interface below."""

from .schemas import CustomerRead
from .service import create_customer, get_customers

__all__ = ["CustomerRead", "create_customer", "get_customers"]
