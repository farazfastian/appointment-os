"""Customers of the current business.

The walking skeleton always creates a new customer. Matching returning customers
(email, or phone plus name) arrives with US-03.
"""

from sqlalchemy.orm import Session

from . import repository
from .models import Customer
from .schemas import CustomerRead


def create_customer(
    session: Session, *, full_name: str, email: str | None, phone: str | None
) -> CustomerRead:
    customer = Customer(
        full_name=full_name.strip(),
        email=email.lower() if email else None,
        phone=phone,
    )
    return CustomerRead.model_validate(repository.insert(session, customer))


def get_customers(session: Session, customer_ids: set[int]) -> dict[int, CustomerRead]:
    rows = repository.by_ids(session, customer_ids)
    return {c.id: CustomerRead.model_validate(c) for c in rows}
