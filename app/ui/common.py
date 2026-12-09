"""Small UI helpers shared by pages."""

from typing import Any

import streamlit as st

from app.ui.api_client import ApiClient, BackendUnavailable


def client() -> ApiClient:
    return ApiClient()


def load_businesses(api: ApiClient) -> list[dict[str, Any]]:
    try:
        return api.businesses()
    except BackendUnavailable:
        st.error(
            "The backend isn't reachable. Start it with "
            "`uv run uvicorn app.main:app --reload`, then reload this page."
        )
        st.stop()
        raise  # unreachable; st.stop() ends the script


def business_selector(api: ApiClient, *, from_link: bool) -> dict[str, Any]:
    """Pick the current business (stand-in for auth until Phase 6, see ADR-0006)."""
    businesses = load_businesses(api)
    if not businesses:
        st.warning("No businesses yet. Run `uv run python scripts/reset_db.py`.")
        st.stop()
    by_slug = {b["slug"]: b for b in businesses}
    linked = st.query_params.get("business")
    if from_link and linked in by_slug:
        return by_slug[linked]
    slugs = list(by_slug)
    index = slugs.index(linked) if linked in by_slug else 0
    chosen = st.sidebar.selectbox(
        "Business", slugs, index=index, format_func=lambda slug: by_slug[slug]["name"]
    )
    st.query_params["business"] = chosen
    return by_slug[chosen]


STATUS_LABELS = {
    "new": "New",
    "in_review": "In review",
    "awaiting_customer": "Awaiting customer",
    "contacted": "Contacted",
    "converted": "Converted",
    "closed": "Closed",
}


def acting_as(api: ApiClient, tenant: str) -> int:
    """Pick which staff member you are (stand-in for login until Phase 6)."""
    staff = api.staff(tenant)
    names = {s["id"]: s["display_name"] for s in staff}
    chosen: int = st.sidebar.selectbox(
        "Acting as",
        list(names),
        format_func=lambda staff_id: names[staff_id],
        key=f"acting_as_{tenant}",
        help="Stand-in for login until Phase 6.",
    )
    return chosen
