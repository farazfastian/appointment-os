"""US-15 follow-up: staff and the log see why an AI call failed, never the key or text."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_llm_client
from app.modules.governance import list_ai_interactions_for
from app.shared.llm import FakeLLMClient, LLMUnavailable
from app.shared.tenancy import set_tenant
from tests.conftest import DENTAL, tenant

VALID = {
    "full_name": "Test Patient Reason",
    "email": "reason@example.com",
    "message": "Teeth cleaning chahiye kal subah.",
}


@pytest.mark.parametrize(
    ("scripted", "reason", "logged"),
    [
        (LLMUnavailable("down", detail="http_404"), "HTTP 404", "http_404"),
        ("not json", "invalid output", "invalid_output"),
    ],
)
def test_failure_reason_is_shown_and_logged(
    client: TestClient,
    session_factory: sessionmaker[Session],
    dental_id: int,
    scripted: str | Exception,
    reason: str,
    logged: str,
) -> None:
    fake = FakeLLMClient([scripted])
    client.app.dependency_overrides[get_llm_client] = lambda: fake  # type: ignore[attr-defined]
    enquiry = client.post("/api/v1/enquiries", headers=tenant(DENTAL), json=VALID).json()
    staff_id = client.get("/api/v1/staff", headers=tenant(DENTAL)).json()[0]["id"]

    response = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/suggestion",
        headers=tenant(DENTAL),
        json={"staff_id": staff_id},
    )

    assert response.status_code == 502
    assert reason in response.json()["message"]
    with session_factory() as session:
        set_tenant(session, dental_id)
        [call] = list_ai_interactions_for(session, "enquiry", enquiry["id"])
    assert call.error == logged
