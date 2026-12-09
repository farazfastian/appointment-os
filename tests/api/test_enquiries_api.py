"""US-01, US-04 and US-11 at the API level."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import DENTAL, SALON, tenant

VALID = {
    "full_name": "Test Patient One",
    "email": "one@example.com",
    "message": "Hi, I'd like a cleaning, I haven't been in two years.",
}


def test_list_businesses(client: TestClient) -> None:
    slugs = [b["slug"] for b in client.get("/api/v1/businesses").json()]
    assert slugs == [DENTAL, SALON]


def test_services_scoped_to_tenant(client: TestClient) -> None:
    dental = {s["name"] for s in client.get("/api/v1/services", headers=tenant(DENTAL)).json()}
    salon = {s["name"] for s in client.get("/api/v1/services", headers=tenant(SALON)).json()}
    assert "Teeth cleaning" in dental
    assert "Haircut" in salon
    assert dental.isdisjoint(salon)


def test_staff_list_scoped_to_tenant(client: TestClient) -> None:
    salon = [s["display_name"] for s in client.get("/api/v1/staff", headers=tenant(SALON)).json()]
    assert salon == ["Front desk", "Stylist A", "Stylist B"]


def test_post_enquiry_returns_201(client: TestClient) -> None:
    response = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=VALID)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "new"
    assert body["channel"] == "web_form"
    assert body["reference"] == f"ENQ-{body['id']:05d}"
    assert body["customer_name"] == "Test Patient One"


def test_create_enquiry_with_preferences(client: TestClient) -> None:
    services = client.get("/api/v1/services", headers=tenant(DENTAL)).json()
    cleaning = next(s for s in services if s["name"] == "Teeth cleaning")
    body = {
        **VALID,
        "preferred_service_id": cleaning["id"],
        "preferred_date": "2026-12-15",
        "preferred_time_of_day": "morning",
    }
    created = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=body).json()
    assert created["preferred_service_id"] == cleaning["id"]
    assert created["preferred_service_name"] == "Teeth cleaning"
    assert created["preferred_date"] == "2026-12-15"
    assert created["preferred_time_of_day"] == "morning"


def test_create_enquiry_uses_header_tenant(client: TestClient) -> None:
    created = client.post("/api/v1/enquiries", headers=tenant(SALON), json=VALID).json()
    salon_ids = {e["id"] for e in client.get("/api/v1/enquiries", headers=tenant(SALON)).json()}
    dental_ids = {e["id"] for e in client.get("/api/v1/enquiries", headers=tenant(DENTAL)).json()}
    assert created["id"] in salon_ids
    assert created["id"] not in dental_ids


def test_list_enquiries_newest_first(client: TestClient) -> None:
    created = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=VALID).json()
    listed = client.get("/api/v1/enquiries", headers=tenant(DENTAL)).json()
    assert listed[0]["id"] == created["id"]
    received = [e["received_at"] for e in listed]
    assert received == sorted(received, reverse=True)


def test_status_counts(client: TestClient) -> None:
    counts = client.get("/api/v1/enquiries/status-counts", headers=tenant(DENTAL)).json()
    assert counts["new"] == 10
    assert set(counts) >= {
        "new",
        "in_review",
        "awaiting_customer",
        "contacted",
        "converted",
        "closed",
    }


def test_requires_email_or_phone(client: TestClient) -> None:
    body = {"full_name": "No Contact", "message": "Can I book something please"}
    response = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=body)
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"email": "not-an-email"}, "email"),
        ({"email": None, "phone": "12345"}, "phone"),
        ({"email": None, "phone": "0300 abc 4567"}, "phone"),
        ({"message": "too short"}, "message"),
        ({"full_name": "A"}, "full_name"),
    ],
)
def test_field_validation(client: TestClient, change: dict[str, Any], field: str) -> None:
    response = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json={**VALID, **change})
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "validation_error"
    assert list(body["fields"]) == [field]


def test_accepts_formatted_phone(client: TestClient) -> None:
    body = {**VALID, "email": None, "phone": "0300-123 4567"}
    assert client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=body).status_code == 201


def test_rule_errors_name_the_field(client: TestClient) -> None:
    body = {**VALID, "preferred_date": "2026-12-01"}
    response = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=body)
    assert response.status_code == 422
    assert list(response.json()["fields"]) == ["preferred_date"]


def test_returning_customer_links_enquiries(client: TestClient) -> None:
    first = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=VALID).json()
    again = {**VALID, "email": VALID["email"].upper()}
    second = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=again).json()
    assert second["customer_id"] == first["customer_id"]
