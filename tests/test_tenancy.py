"""US-12: one business can never read or change another business's data."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.modules.business.models import Business
from app.modules.customers import find_or_create_customer
from app.modules.customers.models import Customer
from app.modules.enquiries.models import Enquiry
from app.modules.governance import Actor
from app.shared.clock import FixedClock
from app.shared.db import Base
from app.shared.tenancy import CrossTenantWrite, MissingTenant, TenantScoped, set_tenant

from .conftest import DENTAL, SALON, tenant


def test_all_models_tenant_scoped() -> None:
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        if cls is Business:
            continue
        assert issubclass(cls, TenantScoped), f"{cls.__name__} must be TenantScoped"


def test_query_without_tenant_raises(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session, pytest.raises(MissingTenant):
        session.scalars(select(Enquiry)).all()


def test_session_sees_only_its_tenant(dental_session: Session, dental_id: int) -> None:
    rows = dental_session.scalars(select(Enquiry)).all()
    assert rows
    assert {row.business_id for row in rows} == {dental_id}


def test_get_by_id_from_other_tenant_returns_none(
    session_factory: sessionmaker[Session], dental_id: int, salon_id: int
) -> None:
    with session_factory() as session:
        set_tenant(session, salon_id)
        salon_enquiry_id = session.scalars(select(Enquiry.id)).first()
    with session_factory() as session:
        set_tenant(session, dental_id)
        assert session.get(Enquiry, salon_enquiry_id) is None


def test_insert_for_other_tenant_rejected(dental_session: Session, salon_id: int) -> None:
    dental_session.add(Customer(business_id=salon_id, full_name="Wrong Tenant", email=None))
    with pytest.raises(CrossTenantWrite):
        dental_session.flush()


def test_insert_stamps_current_tenant(dental_session: Session, dental_id: int) -> None:
    customer = Customer(full_name="Stamped Person", email="stamped@example.com")
    dental_session.add(customer)
    dental_session.flush()
    assert customer.business_id == dental_id


def test_composite_fk_blocks_raw_cross_tenant_link(
    session_factory: sessionmaker[Session], dental_id: int, salon_id: int
) -> None:
    with session_factory() as session:
        set_tenant(session, salon_id)
        salon_customer_id = session.scalars(select(Customer.id)).first()
    with session_factory() as session, pytest.raises(IntegrityError):
        session.execute(
            text(
                "INSERT INTO enquiry (business_id, customer_id, channel, message, status,"
                " received_at, status_changed_at, created_at, updated_at)"
                " VALUES (:b, :c, 'web_form', 'Cross tenant link', 'new',"
                " CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ),
            {"b": dental_id, "c": salon_customer_id},
        )


def test_list_never_returns_other_tenant(client: TestClient) -> None:
    dental = client.get("/api/v1/enquiries", headers=tenant(DENTAL)).json()
    salon = client.get("/api/v1/enquiries", headers=tenant(SALON)).json()
    assert {e["id"] for e in dental}.isdisjoint({e["id"] for e in salon})


def test_counts_scoped(client: TestClient) -> None:
    client.post(
        "/api/v1/enquiries",
        headers=tenant(SALON),
        json={"full_name": "Salon Only", "email": "s@example.com", "message": "Colour please"},
    )
    dental = client.get("/api/v1/enquiries/status-counts", headers=tenant(DENTAL)).json()
    salon = client.get("/api/v1/enquiries/status-counts", headers=tenant(SALON)).json()
    assert dental["new"] == 10
    assert salon["new"] == 11


def test_missing_tenant_400(client: TestClient) -> None:
    response = client.get("/api/v1/enquiries")
    assert response.status_code == 400
    assert response.json()["error"] == "missing_tenant"


def test_unknown_tenant_404(client: TestClient) -> None:
    response = client.get("/api/v1/enquiries", headers=tenant("no-such-business"))
    assert response.status_code == 404
    assert response.json()["error"] == "unknown_tenant"


def test_same_email_two_tenants_two_customers(
    client: TestClient, session_factory: sessionmaker[Session], dental_id: int, salon_id: int
) -> None:
    body = {"full_name": "Test Patient One", "email": "twice@example.com", "message": "Hello there"}
    a = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=body).json()
    b = client.post("/api/v1/enquiries", headers=tenant(SALON), json=body).json()
    assert a["customer_id"] != b["customer_id"]


def test_customer_matching_stays_within_business(
    session_factory: sessionmaker[Session], dental_id: int, salon_id: int, clock: FixedClock
) -> None:
    def find(business_id: int) -> tuple[int, bool]:
        with session_factory() as session:
            set_tenant(session, business_id)
            match = find_or_create_customer(
                session,
                full_name="Test Shared",
                email="shared@example.com",
                phone="+923001234567",
                actor=Actor.customer(),
                clock=clock,
            )
            session.commit()
            return match.customer.id, match.created

    dental_customer, _ = find(dental_id)
    salon_customer, salon_created = find(salon_id)
    assert salon_created
    assert salon_customer != dental_customer
