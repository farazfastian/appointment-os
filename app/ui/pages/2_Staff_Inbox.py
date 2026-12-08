"""Staff inbox for the selected business."""

import streamlit as st

from app.ui.common import business_selector, client

STATUS_LABELS = {
    "new": "New",
    "in_review": "In review",
    "awaiting_customer": "Awaiting customer",
    "contacted": "Contacted",
    "converted": "Converted",
    "closed": "Closed",
}

api = client()
business = business_selector(api, from_link=False)
tenant = business["slug"]

staff = api.staff(tenant)
st.sidebar.selectbox(
    "Acting as",
    [s["id"] for s in staff],
    format_func=lambda staff_id: next(s["display_name"] for s in staff if s["id"] == staff_id),
    key=f"acting_as_{tenant}",
    help="Stand-in for login until Phase 6.",
)

st.title(f"Inbox: {business['name']}")

counts = api.status_counts(tenant)
for column, (status, label) in zip(
    st.columns(len(STATUS_LABELS)), STATUS_LABELS.items(), strict=True
):
    column.metric(label, counts.get(status, 0))

enquiries = api.enquiries(tenant)
if not enquiries:
    st.info("No enquiries yet.")
else:
    st.dataframe(
        [
            {
                "Reference": e["reference"],
                "Received": e["received_at"][:16].replace("T", " ") + " UTC",
                "Customer": e["customer_name"],
                "Service": e["preferred_service_name"] or "",
                "Channel": e["channel"],
                "Status": STATUS_LABELS[e["status"]],
                "Message": e["message"],
            }
            for e in enquiries
        ],
        hide_index=True,
        width="stretch",
    )
