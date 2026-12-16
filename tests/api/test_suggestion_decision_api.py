"""US-16: staff accept, edit or reject an AI suggestion; only that decision changes the enquiry."""

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_llm_client
from app.shared.llm import FakeLLMClient
from tests.conftest import DENTAL, SALON, tenant

SUGGESTED = {
    "service": "Filling",
    "urgency": "soon",
    "preferred_date": "2026-12-09",
    "time_of_day": "afternoon",
    "summary": "Lost filling, wants tomorrow afternoon",
    "injection_suspected": False,
}


@pytest.fixture
def fake(client: TestClient) -> Iterator[FakeLLMClient]:
    fake = FakeLLMClient([])
    client.app.dependency_overrides[get_llm_client] = lambda: fake  # type: ignore[attr-defined]
    yield fake


def _staff_id(client: TestClient, slug: str = DENTAL) -> int:
    return int(client.get("/api/v1/staff", headers=tenant(slug)).json()[0]["id"])


def _service_id(client: TestClient, name: str, slug: str = DENTAL) -> int:
    services = client.get("/api/v1/services", headers=tenant(slug)).json()
    return int(next(s["id"] for s in services if s["name"] == name))


def _suggested(
    client: TestClient, fake: FakeLLMClient, answer: dict[str, Any] | None = None, **form: Any
) -> tuple[dict[str, Any], dict[str, Any]]:
    body = {
        "full_name": "Test Patient Decide",
        "email": "decide@example.com",
        "message": "Filling nikal gayi hai, kal dopahar ko aa sakti hoon?",
    } | form
    enquiry = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=body).json()
    fake.script.append(json.dumps(answer or SUGGESTED))
    suggestion = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/suggestion",
        headers=tenant(DENTAL),
        json={"staff_id": _staff_id(client)},
    ).json()
    return enquiry, suggestion


def _decide(
    client: TestClient, enquiry_id: int, suggestion_id: int, slug: str = DENTAL, **body: Any
) -> Any:
    return client.post(
        f"/api/v1/enquiries/{enquiry_id}/suggestion/{suggestion_id}/decision",
        headers=tenant(slug),
        json=body,
    )


def _detail(client: TestClient, enquiry_id: int) -> dict[str, Any]:
    return dict(client.get(f"/api/v1/enquiries/{enquiry_id}", headers=tenant(DENTAL)).json())


def test_accept_copies_the_suggested_fields_onto_the_enquiry(
    client: TestClient, fake: FakeLLMClient
) -> None:
    enquiry, suggestion = _suggested(client, fake)
    response = _decide(
        client, enquiry["id"], suggestion["id"], staff_id=_staff_id(client), decision="accept"
    )
    assert response.status_code == 200
    detail = _detail(client, enquiry["id"])
    assert detail["preferred_service_name"] == "Filling"
    assert detail["preferred_date"] == "2026-12-09"
    assert detail["preferred_time_of_day"] == "afternoon"
    assert detail["urgency"] == "soon"
    assert detail["suggestion"]["status"] == "accepted"


def test_accept_keeps_existing_values_where_the_ai_found_none(
    client: TestClient, fake: FakeLLMClient
) -> None:
    answer = SUGGESTED | {"time_of_day": "none", "preferred_date": "none"}
    enquiry, suggestion = _suggested(client, fake, answer, preferred_time_of_day="morning")
    _decide(client, enquiry["id"], suggestion["id"], staff_id=_staff_id(client), decision="accept")
    detail = _detail(client, enquiry["id"])
    assert detail["preferred_time_of_day"] == "morning"
    assert detail["preferred_date"] is None


def test_edit_applies_staff_values_and_records_changed_fields(
    client: TestClient, fake: FakeLLMClient
) -> None:
    enquiry, suggestion = _suggested(client, fake)
    cleaning = _service_id(client, "Teeth cleaning")
    response = _decide(
        client,
        enquiry["id"],
        suggestion["id"],
        staff_id=_staff_id(client),
        decision="edit",
        service_id=cleaning,
        urgency="routine",
    )
    assert response.status_code == 200
    detail = _detail(client, enquiry["id"])
    assert detail["preferred_service_name"] == "Teeth cleaning"
    assert detail["urgency"] == "routine"
    assert detail["preferred_date"] == "2026-12-09"
    assert detail["suggestion"]["status"] == "edited"
    event = detail["history"][-1]
    assert event["details"]["changed_fields"] == ["service_id", "urgency"]


def test_reject_changes_nothing_on_the_enquiry(client: TestClient, fake: FakeLLMClient) -> None:
    enquiry, suggestion = _suggested(client, fake)
    _decide(client, enquiry["id"], suggestion["id"], staff_id=_staff_id(client), decision="reject")
    detail = _detail(client, enquiry["id"])
    assert detail["preferred_service_id"] is None
    assert detail["urgency"] is None
    assert detail["suggestion"]["status"] == "rejected"


def test_decision_is_audited_without_values(client: TestClient, fake: FakeLLMClient) -> None:
    enquiry, suggestion = _suggested(client, fake)
    _decide(client, enquiry["id"], suggestion["id"], staff_id=_staff_id(client), decision="accept")
    event = _detail(client, enquiry["id"])["history"][-1]
    assert event["action"] == "enquiry.ai_suggestion_decided"
    assert event["details"] == {
        "suggestion_id": suggestion["id"],
        "decision": "accept",
        "changed_fields": [],
    }
    assert event["actor"] != "System"


def test_only_a_proposed_suggestion_can_be_decided(client: TestClient, fake: FakeLLMClient) -> None:
    enquiry, suggestion = _suggested(client, fake)
    staff_id = _staff_id(client)
    _decide(client, enquiry["id"], suggestion["id"], staff_id=staff_id, decision="reject")
    again = _decide(client, enquiry["id"], suggestion["id"], staff_id=staff_id, decision="accept")
    assert again.status_code == 409
    assert _detail(client, enquiry["id"])["suggestion"]["status"] == "rejected"


@pytest.mark.parametrize(
    ("edit", "field"),
    [
        ({"preferred_date": "2026-12-01"}, "preferred_date"),
        ({"preferred_date": "2027-12-01"}, "preferred_date"),
        ({"service_id": "salon-service"}, "service_id"),
    ],
)
def test_edited_values_are_validated_like_the_form(
    client: TestClient, fake: FakeLLMClient, edit: dict[str, Any], field: str
) -> None:
    if edit.get("service_id") == "salon-service":
        edit = {"service_id": _service_id(client, "Haircut", SALON)}
    enquiry, suggestion = _suggested(client, fake)
    response = _decide(
        client,
        enquiry["id"],
        suggestion["id"],
        staff_id=_staff_id(client),
        decision="edit",
        **edit,
    )
    assert response.status_code == 422
    assert field in response.json()["fields"]
    detail = _detail(client, enquiry["id"])
    assert detail["suggestion"]["status"] == "proposed"
    assert detail["preferred_service_id"] is None


def test_decision_needs_staff_of_this_business(client: TestClient, fake: FakeLLMClient) -> None:
    enquiry, suggestion = _suggested(client, fake)
    response = _decide(
        client,
        enquiry["id"],
        suggestion["id"],
        staff_id=_staff_id(client, SALON),
        decision="accept",
    )
    assert response.status_code == 422
    assert "staff_id" in response.json()["fields"]


def test_cross_tenant_or_unknown_suggestion_404(client: TestClient, fake: FakeLLMClient) -> None:
    enquiry, suggestion = _suggested(client, fake)
    salon_staff = _staff_id(client, SALON)
    other = _decide(
        client, enquiry["id"], suggestion["id"], SALON, staff_id=salon_staff, decision="accept"
    )
    assert other.status_code == 404
    unknown = _decide(
        client, enquiry["id"], suggestion["id"] + 999, staff_id=_staff_id(client), decision="accept"
    )
    assert unknown.status_code == 404
