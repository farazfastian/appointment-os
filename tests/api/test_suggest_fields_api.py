"""US-15: staff ask the AI to suggest fields; the suggestion is stored as a proposal only."""

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.deps import AINotConfigured, get_llm_client
from app.config import Settings
from app.modules.enquiries import PROMPT_VERSION
from app.shared.llm import FakeLLMClient, LLMUnavailable
from tests.conftest import DENTAL, SALON, tenant

VALID = {
    "full_name": "Test Patient Suggest",
    "email": "suggest@example.com",
    "message": "Filling nikal gayi hai, kal dopahar ko aa sakti hoon?",
}
ANSWER = json.dumps(
    {
        "service": "Filling",
        "urgency": "soon",
        "preferred_date": "2026-12-09",
        "time_of_day": "afternoon",
        "summary": "Lost filling, wants tomorrow afternoon",
        "injection_suspected": False,
    }
)


@pytest.fixture
def fake(client: TestClient) -> Iterator[FakeLLMClient]:
    fake = FakeLLMClient([])
    client.app.dependency_overrides[get_llm_client] = lambda: fake  # type: ignore[attr-defined]
    yield fake


def _create(client: TestClient, slug: str = DENTAL) -> dict[str, Any]:
    response = client.post("/api/v1/enquiries", headers=tenant(slug), json=VALID)
    assert response.status_code == 201
    return dict(response.json())


def _staff_id(client: TestClient, slug: str = DENTAL) -> int:
    staff = client.get("/api/v1/staff", headers=tenant(slug)).json()
    return int(staff[0]["id"])


def _suggest(client: TestClient, enquiry_id: int, staff_id: int, slug: str = DENTAL) -> Any:
    return client.post(
        f"/api/v1/enquiries/{enquiry_id}/suggestion",
        headers=tenant(slug),
        json={"staff_id": staff_id},
    )


def test_suggest_fields_saves_a_proposal_and_leaves_the_enquiry_alone(
    client: TestClient, fake: FakeLLMClient
) -> None:
    fake.script.append(ANSWER)
    enquiry = _create(client)

    response = _suggest(client, enquiry["id"], _staff_id(client))

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "proposed"
    assert body["service_name"] == "Filling"
    assert body["service_id"] is not None
    assert (body["urgency"], body["preferred_date"], body["time_of_day"]) == (
        "soon",
        "2026-12-09",
        "afternoon",
    )
    assert body["prompt_version"] == PROMPT_VERSION
    detail = client.get(f"/api/v1/enquiries/{enquiry['id']}", headers=tenant(DENTAL)).json()
    assert detail["preferred_service_id"] is None
    assert detail["preferred_date"] is None
    assert detail["suggestion"]["id"] == body["id"]


def test_prompt_never_contains_customer_name_or_contacts(
    client: TestClient, fake: FakeLLMClient
) -> None:
    fake.script.append(ANSWER)
    enquiry = _create(client)
    _suggest(client, enquiry["id"], _staff_id(client))
    [request] = fake.requests
    sent = request.system + request.user
    assert VALID["message"] in request.user
    assert "Test Patient Suggest" not in sent
    assert "suggest@example.com" not in sent


def test_suggestion_is_audited(client: TestClient, fake: FakeLLMClient) -> None:
    fake.script.append(ANSWER)
    enquiry = _create(client)
    staff_id = _staff_id(client)
    suggestion = _suggest(client, enquiry["id"], staff_id).json()
    detail = client.get(f"/api/v1/enquiries/{enquiry['id']}", headers=tenant(DENTAL)).json()
    event = detail["history"][-1]
    assert event["action"] == "enquiry.ai_suggested"
    assert event["details"] == {
        "suggestion_id": suggestion["id"],
        "prompt_version": PROMPT_VERSION,
        "model": "fake",
        "injection_suspected": False,
    }
    assert event["actor"] != "System"


def test_ai_failure_returns_502_and_keeps_the_call_log(
    client: TestClient, fake: FakeLLMClient
) -> None:
    fake.script.append(LLMUnavailable("down"))
    enquiry = _create(client)
    response = _suggest(client, enquiry["id"], _staff_id(client))
    assert response.status_code == 502
    assert response.json()["error"] == "ai_unavailable"
    detail = client.get(f"/api/v1/enquiries/{enquiry['id']}", headers=tenant(DENTAL)).json()
    assert detail["suggestion"] is None
    assert detail["ai_calls"] == [{"outcome": "unavailable", "prompt_version": PROMPT_VERSION}]


def test_suggest_needs_staff_of_this_business(client: TestClient, fake: FakeLLMClient) -> None:
    enquiry = _create(client)
    response = _suggest(client, enquiry["id"], _staff_id(client, SALON))
    assert response.status_code == 422
    assert "staff_id" in response.json()["fields"]
    assert fake.requests == []


def test_cross_tenant_suggest_404(client: TestClient, fake: FakeLLMClient) -> None:
    enquiry = _create(client, SALON)
    response = _suggest(client, enquiry["id"], _staff_id(client))
    assert response.status_code == 404
    assert fake.requests == []


def test_missing_key_means_ai_not_configured() -> None:
    settings = Settings(
        database_url="sqlite://",
        api_base_url="http://x",
        llm_base_url="https://llm.example/",
        llm_model="m",
        llm_api_key=None,
    )
    with pytest.raises(AINotConfigured):
        get_llm_client(settings)
