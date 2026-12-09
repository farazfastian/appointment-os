"""Customers of the current business, and recognising one who comes back.

Matching order (US-03): same email ignoring case; otherwise same phone and same
name ignoring case and spacing; otherwise a new customer. A shared phone with a
different name is a new customer, because families often share a phone. Matching
never crosses businesses: the session's tenant scope applies to every lookup.
"""

from sqlalchemy.orm import Session

from app.modules.governance import Actor, record_audit_event
from app.shared.clock import Clock

from . import repository
from .models import Customer
from .schemas import CustomerMatch, CustomerRead


def find_or_create_customer(
    session: Session,
    *,
    full_name: str,
    email: str | None,
    phone: str | None,
    actor: Actor,
    clock: Clock,
) -> CustomerMatch:
    """Return the returning customer, or a new one. A match's details are left unchanged."""
    email = email.lower() if email else None
    existing, matched_by = _find_match(session, full_name=full_name, email=email, phone=phone)
    if existing is not None:
        _audit(session, existing.id, "customer.matched", {"matched_by": matched_by}, actor, clock)
        return CustomerMatch(customer=CustomerRead.model_validate(existing), created=False)

    customer = repository.insert(
        session, Customer(full_name=full_name.strip(), email=email, phone=phone)
    )
    _audit(session, customer.id, "customer.created", {}, actor, clock)
    return CustomerMatch(customer=CustomerRead.model_validate(customer), created=True)


def get_customers(session: Session, customer_ids: set[int]) -> dict[int, CustomerRead]:
    rows = repository.by_ids(session, customer_ids)
    return {c.id: CustomerRead.model_validate(c) for c in rows}


def _find_match(
    session: Session, *, full_name: str, email: str | None, phone: str | None
) -> tuple[Customer | None, str]:
    if email:
        by_email = repository.first_by_email(session, email)
        if by_email is not None:
            return by_email, "email"
    if phone:
        name = _comparable(full_name)
        for candidate in repository.by_phone(session, phone):
            if _comparable(candidate.full_name) == name:
                return candidate, "phone_and_name"
    return None, ""


def _comparable(name: str) -> str:
    return " ".join(name.split()).casefold()


def _audit(
    session: Session,
    customer_id: int,
    action: str,
    details: dict[str, str],
    actor: Actor,
    clock: Clock,
) -> None:
    # No names or contact details here: the audit trail must not hold personal data.
    record_audit_event(
        session,
        actor=actor,
        action=action,
        entity_type="customer",
        entity_id=customer_id,
        occurred_at=clock.now(),
        details=details,
    )
