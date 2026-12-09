"""One enquiry in full: customer, message, history, and moving it to its next status."""

import streamlit as st

from app.ui.api_client import ApiError
from app.ui.common import STATUS_LABELS, acting_as, business_selector, client

api = client()
business = business_selector(api, from_link=False)
tenant = business["slug"]
staff_id = acting_as(api, tenant)

enquiries = api.enquiries(tenant)
if not enquiries:
    st.info("No enquiries yet.")
    st.stop()

labels = {e["id"]: f"{e['reference']} · {e['customer_name']}" for e in enquiries}
linked = st.query_params.get("enquiry")
ids = list(labels)
index = ids.index(int(linked)) if linked and linked.isdigit() and int(linked) in labels else 0
enquiry_id: int = st.sidebar.selectbox("Enquiry", ids, index=index, format_func=lambda i: labels[i])
st.query_params["enquiry"] = str(enquiry_id)

try:
    detail = api.enquiry(tenant, enquiry_id)
except ApiError as error:
    st.error(error.message)
    st.stop()

st.title(detail["reference"])
st.caption(f"Status: **{STATUS_LABELS[detail['status']]}** · Channel: {detail['channel']}")

left, right = st.columns(2)
with left:
    st.subheader("Customer")
    st.write(detail["customer_name"])
    st.write(detail["customer_email"] or "No email")
    st.write(detail["customer_phone"] or "No phone")
with right:
    st.subheader("Preferences")
    st.write(f"Service: {detail['preferred_service_name'] or 'Not sure yet'}")
    st.write(f"Date: {detail['preferred_date'] or 'No preference'}")
    st.write(f"Time of day: {detail['preferred_time_of_day'] or 'No preference'}")

st.subheader("Message")
st.text(detail["message"])

st.subheader("AI suggestion")
st.caption("The AI only suggests. Nothing changes on this enquiry until staff decide (US-16).")
if st.button("Suggest fields"):
    with st.spinner("Asking the AI..."):
        try:
            api.suggest_fields(tenant, enquiry_id, staff_id=staff_id)
        except ApiError as error:
            st.error(error.message)
        else:
            st.rerun()
suggestion = detail["suggestion"]
if suggestion:
    if suggestion["injection_suspected"]:
        st.warning(
            "This message seems to contain instructions aimed at the AI. "
            "They were ignored; check the suggestion carefully."
        )
    st.write(f"**Summary:** {suggestion['summary']}")
    st.write(f"Service: {suggestion['service_name'] or 'None found'}")
    st.write(f"Urgency: {suggestion['urgency']}")
    st.write(f"Date: {suggestion['preferred_date'] or 'None found'}")
    st.write(f"Time of day: {suggestion['time_of_day'] or 'None found'}")
    st.caption(
        f"Status: {suggestion['status']} · model {suggestion['model']} · "
        f"prompt {suggestion['prompt_version']}"
    )

st.subheader("Change status")
if detail["allowed_next"]:
    with st.form("status"):
        new_status = st.selectbox(
            "Move to", detail["allowed_next"], format_func=lambda s: STATUS_LABELS[s]
        )
        if st.form_submit_button("Update status"):
            try:
                api.change_status(tenant, enquiry_id, status=new_status, staff_id=staff_id)
            except ApiError as error:
                st.error(error.message)
            else:
                st.rerun()
else:
    st.caption("This enquiry is finished; its status can't change.")

st.subheader("History")
st.dataframe(
    [
        {
            "When": h["occurred_at"][:16].replace("T", " ") + " UTC",
            "Who": h["actor"],
            "What": h["action"],
            "Details": ", ".join(f"{k}: {v}" for k, v in h["details"].items()),
        }
        for h in detail["history"]
    ],
    hide_index=True,
    width="stretch",
)
