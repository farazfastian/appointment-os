"""US-06 (read an enquiry in full) and slim US-07 (change its status) at the API level."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import DENTAL, SALON, tenant

VALID = {
    "full_name": "Test Patient Detail",
    "email": "detail@example.com",
    "phone": "0300 1234567",
    "message": "Hi, I'd like a cleaning next week please.",
}

ALLOWED = {
    "new": {"in_review", "closed"},
    "in_review": {"awaiting_customer", "contacted", "closed"},
    "awaiting_customer": {"in_review", "contacted", "closed"},
    "contacted": {"awaiting_customer", "converted", "closed"},
    "converted": set(),
    "closed": {"in_review"},
}

# A path from `new` to every status, using only allowed steps.
PATH_TO = {
    "new": [],
    "in_review": ["in_review"],
    "awaiting_customer": ["in_review", "awaiting_customer"],
    "contacted": ["in_review", "contacted"],
    "converted": ["in_review", "contacted", "converted"],
    "closed": ["closed"],
}


def _create(client: TestClient, slug: str = DENTAL) -> dict[str, Any]:
    response = client.post("/api/v1/enquiries", headers=tenant(slug), json=VALID)
    assert response.status_code == 201
    return dict(response.json())


def _staff_id(client: TestClient, name: str, slug: str = DENTAL) -> int:
    staff = client.get("/api/v1/staff", headers=tenant(slug)).json()
    return int(next(s["id"] for s in staff if s["display_name"] == name))


def _change(client: TestClient, enquiry_id: int, status: str, staff_id: int) -> Any:
    return client.post(
        f"/api/v1/enquiries/{enquiry_id}/status",
        headers=tenant(DENTAL),
        json={"status": status, "staff_id": staff_id},
    )


def _get(client: TestClient, enquiry_id: int, slug: str = DENTAL) -> Any:
    return client.get(f"/api/v1/enquiries/{enquiry_id}", headers=tenant(slug))


def test_enquiry_detail_shows_customer_and_message(client: TestClient) -> None:
    created = _create(client)
    detail = _get(client, created["id"]).json()
    assert detail["reference"] == created["reference"]
    assert detail["message"] == VALID["message"]
    assert detail["customer_name"] == "Test Patient Detail"
    assert detail["customer_email"] == "detail@example.com"
    assert detail["customer_phone"] == "+923001234567"


def test_enquiry_detail_includes_history(client: TestClient) -> None:
    created = _create(client)
    receptionist = _staff_id(client, "Receptionist")
    assert _change(client, created["id"], "in_review", receptionist).status_code == 200
    assert _change(client, created["id"], "contacted", receptionist).status_code == 200

    history = _get(client, created["id"]).json()["history"]
    assert [h["action"] for h in history] == [
        "enquiry.created",
        "enquiry.status_changed",
        "enquiry.status_changed",
    ]
    assert [h["actor"] for h in history] == ["Customer", "Receptionist", "Receptionist"]
    assert history[1]["details"] == {"from": "new", "to": "in_review"}
    assert history[2]["details"] == {"from": "in_review", "to": "contacted"}
    assert all(h["occurred_at"] for h in history)


def test_get_missing_enquiry_404(client: TestClient) -> None:
    response = _get(client, 999_999)
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"


def test_cross_tenant_get_404(client: TestClient) -> None:
    created = _create(client, SALON)
    assert _get(client, created["id"], DENTAL).status_code == 404


def test_change_status_allowed(client: TestClient) -> None:
    created = _create(client)
    response = _change(client, created["id"], "in_review", _staff_id(client, "Dentist A"))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "in_review"
    assert body["status_changed_at"] is not None


@pytest.mark.parametrize("current", list(ALLOWED))
def test_allowed_next_statuses(client: TestClient, current: str) -> None:
    created = _create(client)
    staff_id = _staff_id(client, "Receptionist")
    for step in PATH_TO[current]:
        assert _change(client, created["id"], step, staff_id).status_code == 200
    detail = _get(client, created["id"]).json()
    assert detail["status"] == current
    assert set(detail["allowed_next"]) == ALLOWED[current]


def test_disallowed_change_409_and_nothing_written(client: TestClient) -> None:
    created = _create(client)
    response = _change(client, created["id"], "converted", _staff_id(client, "Receptionist"))
    assert response.status_code == 409
    assert response.json()["error"] == "invalid_transition"
    detail = _get(client, created["id"]).json()
    assert detail["status"] == "new"
    assert len(detail["history"]) == 1


def test_status_change_needs_staff_of_this_business(client: TestClient) -> None:
    created = _create(client)
    salon_staff = _staff_id(client, "Stylist A", SALON)
    response = _change(client, created["id"], "in_review", salon_staff)
    assert response.status_code == 422
    assert list(response.json()["fields"]) == ["staff_id"]


def test_cross_tenant_status_change_404(client: TestClient) -> None:
    created = _create(client, SALON)
    response = _change(client, created["id"], "in_review", _staff_id(client, "Receptionist"))
    assert response.status_code == 404
