"""Public enquiry form. The business comes from the link: ?business=<slug>."""

from typing import Any

import streamlit as st

from app.ui.api_client import ApiError
from app.ui.common import business_selector, client

TIMES = {
    "No preference": None,
    "Morning": "morning",
    "Afternoon": "afternoon",
    "Evening": "evening",
    "Any time": "any",
}

api = client()
business = business_selector(api, from_link=True)
st.title(f"Contact {business['name']}")
st.caption("Tell us what you need and we'll get back to you.")

services = api.services(business["slug"])
service_names = {"Not sure yet": None} | {s["name"]: s["id"] for s in services}

errors: dict[str, str] = st.session_state.get("enquiry_errors", {})


def field_error(name: str) -> None:
    """Show the API's message for this field, if any, right under the input."""
    if name in errors:
        st.markdown(f":red[{errors[name]}]")


with st.form("enquiry", clear_on_submit=False):
    full_name = st.text_input("Your name")
    field_error("full_name")
    email = st.text_input("Email")
    field_error("email")
    phone = st.text_input("Phone", placeholder="0300 1234567")
    field_error("phone")
    service = st.selectbox("Service", list(service_names))
    field_error("preferred_service_id")
    preferred_date = st.date_input("Preferred date", value=None)
    field_error("preferred_date")
    time_of_day = st.selectbox("Preferred time of day", list(TIMES))
    message = st.text_area("How can we help?")
    field_error("message")
    submitted = st.form_submit_button("Send enquiry")

if submitted:
    payload: dict[str, Any] = {
        "full_name": full_name,
        "email": email or None,
        "phone": phone or None,
        "message": message,
        "preferred_service_id": service_names[service],
        "preferred_date": preferred_date.isoformat() if preferred_date else None,
        "preferred_time_of_day": TIMES[time_of_day],
    }
    try:
        created = api.submit_enquiry(business["slug"], payload)
    except ApiError as error:
        # Rerun so each message appears under its own field.
        st.session_state["enquiry_errors"] = error.fields or {"_": error.message}
        st.rerun()
    else:
        st.session_state.pop("enquiry_errors", None)
        st.success(f"Thank you. Your reference is **{created['reference']}**.")
elif errors:
    st.error(errors.get("_", "Please fix the highlighted fields."))
