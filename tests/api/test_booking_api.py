"""US-17 at the API level: book an enquiry into a free slot."""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.modules.governance import list_events_for
from app.shared.tenancy import set_tenant
from tests.conftest import DENTAL, SALON, tenant

WEDNESDAY = "2026-12-09"
VALID = {
    "full_name": "Test Patient Booking",
    "email": "booking@example.com",
    "phone": "0300 7654321",
    "message": "I'd like a check-up on Wednesday please.",
}


def _create(client: TestClient, slug: str = DENTAL) -> dict[str, Any]:
    response = client.post("/api/v1/enquiries", headers=tenant(slug), json=VALID)
    assert response.status_code == 201
    return dict(response.json())


def _staff_id(client: TestClient, name: str, slug: str = DENTAL) -> int:
    staff = client.get("/api/v1/staff", headers=tenant(slug)).json()
    return int(next(s["id"] for s in staff if s["display_name"] == name))


def _service_id(client: TestClient, name: str | None = None, slug: str = DENTAL) -> int:
    services = client.get("/api/v1/services", headers=tenant(slug)).json()
    return int(next(s["id"] for s in services if name is None or s["name"] == name))


def _free(client: TestClient, service_id: int, **params: str) -> list[dict[str, Any]]:
    response = client.get(
        "/api/v1/booking/free-slots",
        headers=tenant(DENTAL),
        params={"service_id": service_id, "date": WEDNESDAY, **params},
    )
    assert response.status_code == 200
    return list(response.json())


def _book(client: TestClient, enquiry_id: int, slug: str = DENTAL, **body: Any) -> Any:
    return client.post(f"/api/v1/enquiries/{enquiry_id}/booking", headers=tenant(slug), json=body)


def _first_free(client: TestClient, service_id: int) -> dict[str, Any]:
    return _free(client, service_id)[0]


def test_booking_creates_appointment_and_converts_enquiry(
    client: TestClient, session_factory: sessionmaker[Session], dental_id: int
) -> None:
    enquiry = _create(client)
    receptionist = _staff_id(client, "Receptionist")
    consultation = _service_id(client, "Dental consultation")
    slot = _first_free(client, consultation)

    response = _book(
        client,
        enquiry["id"],
        staff_id=receptionist,
        practitioner_id=slot["staff_id"],
        service_id=consultation,
        starts_at=slot["starts_at"],
    )

    assert response.status_code == 201
    appointment = response.json()
    assert appointment["enquiry_id"] == enquiry["id"]
    assert appointment["customer_id"] == enquiry["customer_id"]
    assert appointment["staff_id"] == slot["staff_id"]
    assert appointment["service_id"] == consultation
    assert appointment["starts_at"] == slot["starts_at"]
    assert appointment["status"] == "booked"

    detail = client.get(f"/api/v1/enquiries/{enquiry['id']}", headers=tenant(DENTAL)).json()
    assert detail["status"] == "converted"
    assert detail["appointment"]["id"] == appointment["id"]
    changes = [h for h in detail["history"] if h["action"] == "enquiry.status_changed"]
    assert changes[-1]["details"] == {"from": "new", "to": "converted", "via": "booking"}

    remaining = _free(client, consultation)
    assert not any(
        s["staff_id"] == slot["staff_id"] and s["starts_at"] == slot["starts_at"] for s in remaining
    )

    with session_factory() as session:
        set_tenant(session, dental_id)
        events = list_events_for(session, "appointment", appointment["id"])
    assert [e.action for e in events] == ["appointment.booked"]
    assert events[0].actor_id == receptionist


def test_cannot_double_book(client: TestClient) -> None:
    first, second = _create(client), _create(client)
    receptionist = _staff_id(client, "Receptionist")
    consultation = _service_id(client, "Dental consultation")
    slot = _first_free(client, consultation)
    body = {
        "staff_id": receptionist,
        "practitioner_id": slot["staff_id"],
        "service_id": consultation,
        "starts_at": slot["starts_at"],
    }
    assert _book(client, first["id"], **body).status_code == 201

    response = _book(client, second["id"], **body)

    assert response.status_code == 409
    assert response.json()["error"] == "slot_taken"
    detail = client.get(f"/api/v1/enquiries/{second['id']}", headers=tenant(DENTAL)).json()
    assert detail["status"] == "new"
    assert detail["appointment"] is None


def test_booking_needs_a_real_free_start(client: TestClient) -> None:
    enquiry = _create(client)
    receptionist = _staff_id(client, "Receptionist")
    dentist_a = _staff_id(client, "Dentist A")
    filling = _service_id(client, "Filling")  # 60 minutes: two blocks

    not_on_a_block = _book(
        client,
        enquiry["id"],
        staff_id=receptionist,
        practitioner_id=dentist_a,
        service_id=filling,
        starts_at=f"{WEDNESDAY}T10:15:00+05:00",
    )
    runs_past_closing = _book(
        client,
        enquiry["id"],
        staff_id=receptionist,
        practitioner_id=dentist_a,
        service_id=filling,
        starts_at=f"{WEDNESDAY}T18:30:00+05:00",
    )

    for response in (not_on_a_block, runs_past_closing):
        assert response.status_code == 422
        assert "starts_at" in response.json()["fields"]
    detail = client.get(f"/api/v1/enquiries/{enquiry['id']}", headers=tenant(DENTAL)).json()
    assert detail["status"] == "new"


def test_cannot_book_a_converted_or_closed_enquiry(client: TestClient) -> None:
    receptionist = _staff_id(client, "Receptionist")
    consultation = _service_id(client, "Dental consultation")
    booked, closed = _create(client), _create(client)
    first, second = _free(client, consultation)[:2]

    def body(slot: dict[str, Any]) -> dict[str, Any]:
        return {
            "staff_id": receptionist,
            "practitioner_id": slot["staff_id"],
            "service_id": consultation,
            "starts_at": slot["starts_at"],
        }

    assert _book(client, booked["id"], **body(first)).status_code == 201
    client.post(
        f"/api/v1/enquiries/{closed['id']}/status",
        headers=tenant(DENTAL),
        json={"status": "closed", "staff_id": receptionist},
    )

    for enquiry in (booked, closed):
        response = _book(client, enquiry["id"], **body(second))
        assert response.status_code == 409
        assert response.json()["error"] == "invalid_transition"
    assert any(s["starts_at"] == second["starts_at"] for s in _free(client, consultation))


def test_cross_tenant_booking_is_refused(client: TestClient) -> None:
    dental_enquiry, salon_enquiry = _create(client), _create(client, SALON)
    receptionist = _staff_id(client, "Receptionist")
    consultation = _service_id(client, "Dental consultation")
    slot = _first_free(client, consultation)
    salon_staff = _staff_id(
        client,
        client.get("/api/v1/staff", headers=tenant(SALON)).json()[0]["display_name"],
        SALON,
    )
    salon_service = _service_id(client, slug=SALON)
    body = {
        "staff_id": receptionist,
        "practitioner_id": slot["staff_id"],
        "service_id": consultation,
        "starts_at": slot["starts_at"],
    }

    other_practitioner = _book(
        client, dental_enquiry["id"], **{**body, "practitioner_id": salon_staff}
    )
    other_service = _book(client, dental_enquiry["id"], **{**body, "service_id": salon_service})
    other_staff = _book(client, dental_enquiry["id"], **{**body, "staff_id": salon_staff})
    other_enquiry = _book(client, salon_enquiry["id"], **body)

    assert other_practitioner.status_code == 422
    assert "practitioner_id" in other_practitioner.json()["fields"]
    assert other_service.status_code == 422
    assert "service_id" in other_service.json()["fields"]
    assert other_staff.status_code == 422
    assert "staff_id" in other_staff.json()["fields"]
    assert other_enquiry.status_code == 404
    detail = client.get(f"/api/v1/enquiries/{dental_enquiry['id']}", headers=tenant(DENTAL))
    assert detail.json()["status"] == "new"
    assert any(s["starts_at"] == slot["starts_at"] for s in _free(client, consultation))


def test_free_slots_route_needs_a_tenant_and_a_service_of_this_business(
    client: TestClient,
) -> None:
    salon_service = _service_id(client, slug=SALON)
    response = client.get(
        "/api/v1/booking/free-slots",
        headers=tenant(DENTAL),
        params={"service_id": salon_service, "date": WEDNESDAY},
    )
    assert response.status_code == 422
    assert "service_id" in response.json()["fields"]
    no_tenant = client.get(
        "/api/v1/booking/free-slots", params={"service_id": salon_service, "date": WEDNESDAY}
    )
    assert no_tenant.status_code == 400
