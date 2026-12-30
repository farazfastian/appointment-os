"""US-19 at the API level: staff ask the AI to propose a slot; it is stored, never booked."""

import json
from collections.abc import Iterator
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_llm_client
from app.modules.booking import SLOT_PROMPT_VERSION
from app.modules.booking.models import SlotProposal
from app.modules.enquiries.models import Enquiry
from app.modules.governance import list_ai_interactions_for
from app.shared.llm import FakeLLMClient, LLMResponse, ToolCall
from app.shared.tenancy import set_tenant
from tests.conftest import DENTAL, SALON, tenant

WEDNESDAY = "2026-12-09"
KARACHI = ZoneInfo("Asia/Karachi")
SECRET = "Test Patient Proposal 0300 1112223 daant saaf karwane hain"
VALID = {
    "full_name": "Test Patient Proposal",
    "email": "proposal@example.com",
    "message": f"{SECRET}, Wednesday morning please.",
}


@pytest.fixture
def fake(client: TestClient) -> Iterator[FakeLLMClient]:
    fake = FakeLLMClient([])
    client.app.dependency_overrides[get_llm_client] = lambda: fake  # type: ignore[attr-defined]
    yield fake


def _create(client: TestClient, slug: str = DENTAL, **extra: Any) -> dict[str, Any]:
    response = client.post("/api/v1/enquiries", headers=tenant(slug), json={**VALID, **extra})
    assert response.status_code == 201
    return dict(response.json())


def _staff_id(client: TestClient, slug: str = DENTAL) -> int:
    return int(client.get("/api/v1/staff", headers=tenant(slug)).json()[0]["id"])


def _service_id(client: TestClient, name: str, slug: str = DENTAL) -> int:
    services = client.get("/api/v1/services", headers=tenant(slug)).json()
    return int(next(s["id"] for s in services if s["name"] == name))


def _propose(client: TestClient, enquiry_id: int, slug: str = DENTAL) -> Any:
    return client.post(
        f"/api/v1/enquiries/{enquiry_id}/slot-proposal",
        headers=tenant(slug),
        json={"staff_id": _staff_id(client, slug)},
    )


def _first_free(client: TestClient, service: str = "Teeth cleaning") -> dict[str, Any]:
    response = client.get(
        "/api/v1/booking/free-slots",
        headers=tenant(DENTAL),
        params={"service_id": _service_id(client, service), "date": WEDNESDAY},
    )
    return dict(response.json()[0])


def _search(call_id: str = "c1", service: str = "Teeth cleaning") -> LLMResponse:
    args = {
        "service": service,
        "from_date": WEDNESDAY,
        "to_date": WEDNESDAY,
        "time_of_day": "any",
    }
    call = ToolCall(id=call_id, name="find_free_slots", arguments=json.dumps(args))
    return LLMResponse(text="", model="fake-model", tool_calls=(call,))


def _answer(slot: dict[str, Any], *, start: str | None = None) -> LLMResponse:
    # The API gives UTC; the model answers in the business's local time.
    at = datetime.fromisoformat(slot["starts_at"]).astimezone(KARACHI)
    body = {
        "route": "propose",
        "service": "Teeth cleaning",
        "practitioner": slot["staff_name"],
        "date": at.date().isoformat(),
        "start": start or at.strftime("%H:%M"),
        "injection_suspected": False,
    }
    return LLMResponse(text=json.dumps(body), model="fake-model", input_tokens=50)


def test_tool_call_is_run_and_proposal_saved(
    client: TestClient,
    fake: FakeLLMClient,
    session_factory: sessionmaker[Session],
    dental_id: int,
) -> None:
    enquiry = _create(client)
    slot = _first_free(client)
    fake.script.extend([_search(), _answer(slot)])

    response = _propose(client, enquiry["id"])

    assert response.status_code == 201
    body = response.json()
    assert body["outcome"] == "proposed"
    proposal = body["proposal"]
    assert proposal["status"] == "proposed"
    assert proposal["service_name"] == "Teeth cleaning"
    assert (proposal["staff_id"], proposal["staff_name"]) == (slot["staff_id"], slot["staff_name"])
    assert proposal["starts_at"] == slot["starts_at"]
    assert proposal["prompt_version"] == SLOT_PROMPT_VERSION
    assert proposal["model"] == "fake-model"
    # The tool result went back to the model as a tool message, for this business only.
    tool_result = json.loads(fake.requests[1].history[-1]["content"])
    assert tool_result[0]["date"] == WEDNESDAY
    staff = {s["display_name"] for s in client.get("/api/v1/staff", headers=tenant(DENTAL)).json()}
    assert {f["practitioner"] for f in tool_result[0]["free"]} <= staff
    # Stored, not booked: the enquiry is unchanged and shows the proposal.
    detail = client.get(f"/api/v1/enquiries/{enquiry['id']}", headers=tenant(DENTAL)).json()
    assert detail["status"] == "new"
    assert detail["appointment"] is None
    assert detail["slot_proposal"]["id"] == proposal["id"]
    with session_factory() as session:
        set_tenant(session, dental_id)
        rows = session.scalars(select(SlotProposal)).all()
        assert [r.status for r in rows] == ["proposed"]


@pytest.mark.parametrize("reason", ["urgent", "staff_review"])
def test_urgent_or_staff_review_is_routed_to_staff(
    client: TestClient,
    fake: FakeLLMClient,
    session_factory: sessionmaker[Session],
    dental_id: int,
    reason: str,
) -> None:
    if reason == "staff_review":
        enquiry = _create(client, preferred_service_id=_service_id(client, "Emergency appointment"))
    else:
        enquiry = _create(client)
        with session_factory() as session:
            set_tenant(session, dental_id)
            row = session.get(Enquiry, enquiry["id"])
            assert row is not None
            row.urgency = "urgent"
            session.commit()

    response = _propose(client, enquiry["id"])

    assert response.status_code == 200
    assert response.json() == {"outcome": "routed_to_staff", "proposal": None}
    assert fake.requests == []
    with session_factory() as session:
        set_tenant(session, dental_id)
        assert session.scalars(select(SlotProposal)).all() == []


def test_invalid_proposed_slot_is_dropped(
    client: TestClient,
    fake: FakeLLMClient,
    session_factory: sessionmaker[Session],
    dental_id: int,
) -> None:
    enquiry = _create(client)
    slot = _first_free(client)
    fake.script.extend([_search(), _answer(slot, start="03:00")])

    response = _propose(client, enquiry["id"])

    assert response.status_code == 200
    assert response.json() == {"outcome": "no_valid_proposal", "proposal": None}
    with session_factory() as session:
        set_tenant(session, dental_id)
        assert session.scalars(select(SlotProposal)).all() == []


def test_tool_loop_is_capped(
    client: TestClient,
    fake: FakeLLMClient,
    session_factory: sessionmaker[Session],
    dental_id: int,
) -> None:
    enquiry = _create(client)
    fake.script.extend([_search(f"c{i}") for i in range(4)])

    response = _propose(client, enquiry["id"])

    assert response.status_code == 502
    assert response.json()["error"] == "ai_unavailable"
    with session_factory() as session:
        set_tenant(session, dental_id)
        calls = list_ai_interactions_for(session, "enquiry", enquiry["id"])
    assert [c.outcome.value for c in calls] == ["ok", "ok", "ok", "invalid_output"]
    assert calls[-1].error == "tool_cap"


def test_unknown_tool_is_502_and_logged(
    client: TestClient,
    fake: FakeLLMClient,
    session_factory: sessionmaker[Session],
    dental_id: int,
) -> None:
    enquiry = _create(client)
    call = ToolCall(id="c1", name="book_slot", arguments="{}")
    fake.script.append(LLMResponse(text="", model="fake-model", tool_calls=(call,)))

    response = _propose(client, enquiry["id"])

    assert response.status_code == 502
    with session_factory() as session:
        set_tenant(session, dental_id)
        calls = list_ai_interactions_for(session, "enquiry", enquiry["id"])
    assert [(c.outcome.value, c.error) for c in calls] == [("invalid_output", "unknown_tool")]


def test_tool_calls_are_logged_without_text(
    client: TestClient,
    fake: FakeLLMClient,
    session_factory: sessionmaker[Session],
    dental_id: int,
) -> None:
    enquiry = _create(client)
    slot = _first_free(client)
    fake.script.extend([_search(), _answer(slot)])

    assert _propose(client, enquiry["id"]).status_code == 201

    with session_factory() as session:
        set_tenant(session, dental_id)
        calls = list_ai_interactions_for(session, "enquiry", enquiry["id"])
    assert [(c.purpose, c.outcome.value, c.tool_calls) for c in calls] == [
        ("slot_proposal", "ok", 1),
        ("slot_proposal", "ok", 0),
    ]
    assert {c.prompt_version for c in calls} == {SLOT_PROMPT_VERSION}
    logged = " ".join(c.model_dump_json() for c in calls)
    for text in ("Test Patient", "0300", "daant", "Teeth cleaning", WEDNESDAY):
        assert text not in logged


def test_slot_proposal_stays_within_business(
    client: TestClient, fake: FakeLLMClient, session_factory: sessionmaker[Session], salon_id: int
) -> None:
    dental_enquiry = _create(client)

    assert _propose(client, dental_enquiry["id"], slug=SALON).status_code == 404
    assert fake.requests == []

    # A salon enquiry's tool only knows salon services and staff.
    salon_enquiry = _create(client, slug=SALON)
    fake.script.extend([_search(service="Teeth cleaning")])
    response = _propose(client, salon_enquiry["id"], slug=SALON)
    assert response.status_code == 502
    tool = fake.requests[0].tools[0]
    assert "Teeth cleaning" not in tool["function"]["parameters"]["properties"]["service"]["enum"]
