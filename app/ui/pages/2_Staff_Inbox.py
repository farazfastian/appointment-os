"""Staff inbox for the selected business."""

import streamlit as st

from app.ui.common import STATUS_LABELS, acting_as, business_selector, client

api = client()
business = business_selector(api, from_link=False)
tenant = business["slug"]

acting_as(api, tenant)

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
                "Open": f"Enquiry_Detail?business={tenant}&enquiry={e['id']}",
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
        column_config={"Open": st.column_config.LinkColumn("Open", display_text="Open")},
    )
