from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Customer


def insert(session: Session, customer: Customer) -> Customer:
    session.add(customer)
    session.flush()
    return customer


def by_ids(session: Session, customer_ids: set[int]) -> list[Customer]:
    if not customer_ids:
        return []
    return list(session.scalars(select(Customer).where(Customer.id.in_(customer_ids))))


def first_by_email(session: Session, email: str) -> Customer | None:
    query = select(Customer).where(Customer.email == email).order_by(Customer.id)
    return session.scalars(query).first()


def by_phone(session: Session, phone: str) -> list[Customer]:
    query = select(Customer).where(Customer.phone == phone).order_by(Customer.id)
    return list(session.scalars(query))
