"""The only place the UI talks to the backend (ADR-0003). No database or module imports here."""

from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings


class BackendUnavailable(Exception):
    """The API isn't running or can't be reached."""


@dataclass
class ApiError(Exception):
    status_code: int
    code: str
    message: str
    fields: dict[str, str]


class ApiClient:
    def __init__(self, base_url: str | None = None, *, timeout: float = 5.0) -> None:
        self._base_url = base_url or get_settings().api_base_url
        self._timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        *,
        tenant: str | None = None,
        json: Any = None,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        headers = {"X-Tenant": tenant} if tenant else {}
        try:
            response = httpx.request(
                method,
                f"{self._base_url}{path}",
                headers=headers,
                json=json,
                params=params,
                timeout=timeout or self._timeout,
            )
        except httpx.TransportError as exc:
            raise BackendUnavailable(str(exc)) from exc
        if response.is_error:
            body = response.json() if response.content else {}
            raise ApiError(
                status_code=response.status_code,
                code=body.get("error", "error"),
                message=body.get("message", "Something went wrong."),
                fields=body.get("fields", {}),
            )
        return response.json()

    def businesses(self) -> list[dict[str, Any]]:
        return list(self._request("GET", "/api/v1/businesses"))

    def services(self, tenant: str) -> list[dict[str, Any]]:
        return list(self._request("GET", "/api/v1/services", tenant=tenant))

    def staff(self, tenant: str) -> list[dict[str, Any]]:
        return list(self._request("GET", "/api/v1/staff", tenant=tenant))

    def submit_enquiry(self, tenant: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request("POST", "/api/v1/enquiries", tenant=tenant, json=payload))

    def enquiries(self, tenant: str) -> list[dict[str, Any]]:
        return list(self._request("GET", "/api/v1/enquiries", tenant=tenant))

    def status_counts(self, tenant: str) -> dict[str, int]:
        return dict(self._request("GET", "/api/v1/enquiries/status-counts", tenant=tenant))

    def enquiry(self, tenant: str, enquiry_id: int) -> dict[str, Any]:
        return dict(self._request("GET", f"/api/v1/enquiries/{enquiry_id}", tenant=tenant))

    def change_status(
        self, tenant: str, enquiry_id: int, *, status: str, staff_id: int
    ) -> dict[str, Any]:
        body = {"status": status, "staff_id": staff_id}
        path = f"/api/v1/enquiries/{enquiry_id}/status"
        return dict(self._request("POST", path, tenant=tenant, json=body))

    def suggest_fields(self, tenant: str, enquiry_id: int, *, staff_id: int) -> dict[str, Any]:
        """Ask the AI for a suggestion. Slower than other calls, so it gets a longer timeout."""
        path = f"/api/v1/enquiries/{enquiry_id}/suggestion"
        body = {"staff_id": staff_id}
        return dict(self._request("POST", path, tenant=tenant, json=body, timeout=90.0))

    def decide_suggestion(
        self, tenant: str, enquiry_id: int, suggestion_id: int, body: dict[str, Any]
    ) -> dict[str, Any]:
        path = f"/api/v1/enquiries/{enquiry_id}/suggestion/{suggestion_id}/decision"
        return dict(self._request("POST", path, tenant=tenant, json=body))

    def free_slots(
        self, tenant: str, *, service_id: int, on: str, time_of_day: str | None
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"service_id": service_id, "date": on}
        if time_of_day:
            params["time_of_day"] = time_of_day
        return list(
            self._request("GET", "/api/v1/booking/free-slots", tenant=tenant, params=params)
        )

    def propose_slot(self, tenant: str, enquiry_id: int, *, staff_id: int) -> dict[str, Any]:
        """Ask the AI to propose a slot (US-19). Several model calls, so a longer timeout."""
        path = f"/api/v1/enquiries/{enquiry_id}/slot-proposal"
        body = {"staff_id": staff_id}
        return dict(self._request("POST", path, tenant=tenant, json=body, timeout=120.0))

    def book_enquiry(self, tenant: str, enquiry_id: int, body: dict[str, Any]) -> dict[str, Any]:
        path = f"/api/v1/enquiries/{enquiry_id}/booking"
        return dict(self._request("POST", path, tenant=tenant, json=body))
