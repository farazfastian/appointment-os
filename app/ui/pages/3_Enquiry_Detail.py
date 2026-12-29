"""One enquiry in full: customer, message, AI help, booking, status and history."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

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
    st.write(f"Urgency: {detail['urgency'] or 'Not set'}")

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
    if suggestion["status"] == "proposed":

        def decide(body: dict[str, object]) -> None:
            try:
                api.decide_suggestion(tenant, enquiry_id, suggestion["id"], body)
            except ApiError as error:
                st.error(error.message)
            else:
                st.rerun()

        accept_col, reject_col = st.columns(2)
        if accept_col.button("Accept suggestion", type="primary"):
            decide({"staff_id": staff_id, "decision": "accept"})
        if reject_col.button("Reject suggestion"):
            decide({"staff_id": staff_id, "decision": "reject"})
        with st.expander("Edit before accepting"), st.form("edit_suggestion"):
            services = {s["name"]: s["id"] for s in api.services(tenant)}
            names = list(services)
            current = suggestion["service_name"]
            service = st.selectbox(
                "Service", names, index=names.index(current) if current in names else 0
            )
            levels = ["routine", "soon", "urgent"]
            urgency = st.selectbox("Urgency", levels, index=levels.index(suggestion["urgency"]))
            suggested_day = suggestion["preferred_date"]
            day = st.date_input(
                "Date", value=date.fromisoformat(suggested_day) if suggested_day else None
            )
            times = ["morning", "afternoon", "evening", "any"]
            time_of_day = st.selectbox(
                "Time of day",
                times,
                index=times.index(suggestion["time_of_day"])
                if suggestion["time_of_day"] in times
                else 3,
            )
            if st.form_submit_button("Save edited values"):
                decide(
                    {
                        "staff_id": staff_id,
                        "decision": "edit",
                        "service_id": services[service],
                        "urgency": urgency,
                        "preferred_date": day.isoformat() if day else None,
                        "time_of_day": time_of_day,
                    }
                )

st.subheader("Book")
appointment = detail["appointment"]
zone = ZoneInfo(business["timezone"])


def local(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(zone)


if appointment:
    staff_names = {s["id"]: s["display_name"] for s in api.staff(tenant)}
    service_names = {s["id"]: s["name"] for s in api.services(tenant)}
    st.success(
        f"Booked: {service_names.get(appointment['service_id'], 'service')} with "
        f"{staff_names.get(appointment['staff_id'], 'staff')} on "
        f"{local(appointment['starts_at']):%a %d %b %Y, %H:%M}"
    )
elif detail["status"] in ("converted", "closed"):
    st.caption("This enquiry can't be booked in its current status.")
else:
    st.markdown("**AI slot proposal**")
    st.caption(
        "The AI searches free slots with a read-only tool and proposes one. "
        "Nothing is booked: book it below if it looks right."
    )
    outcome_messages = {
        "routed_to_staff": "Routed to staff: urgent or needs staff review, so the AI didn't "
        "propose a slot. Please pick one yourself.",
        "no_valid_proposal": "The AI didn't find a valid slot. Please pick one yourself.",
    }
    if st.button("Propose slot"):
        with st.spinner("Asking the AI..."):
            try:
                result = api.propose_slot(tenant, enquiry_id, staff_id=staff_id)
            except ApiError as error:
                st.error(error.message)
            else:
                if result["outcome"] == "proposed":
                    st.rerun()
                st.info(outcome_messages[result["outcome"]])
    proposal = detail["slot_proposal"]
    if proposal and proposal["status"] == "proposed":
        if proposal["injection_suspected"]:
            st.warning(
                "The message seemed to contain instructions for the AI. They were ignored; "
                "check the proposal carefully."
            )
        st.info(
            f"Proposed: {proposal['service_name']} with {proposal['staff_name']} on "
            f"{local(proposal['starts_at']):%a %d %b %Y, %H:%M}"
        )
        st.caption(f"model {proposal['model']} · prompt {proposal['prompt_version']}")

    st.markdown("**Pick a slot**")
    services = {s["name"]: s["id"] for s in api.services(tenant)}
    names = list(services)
    wanted = detail["preferred_service_name"]
    service_col, day_col, time_col = st.columns(3)
    service_name = service_col.selectbox(
        "Service", names, index=names.index(wanted) if wanted in names else 0, key="book_service"
    )
    preferred = detail["preferred_date"]
    day = day_col.date_input(
        "Date", value=date.fromisoformat(preferred) if preferred else date.today(), key="book_day"
    )
    times = ["any", "morning", "afternoon", "evening"]
    wanted_time = detail["preferred_time_of_day"]
    time_of_day = time_col.selectbox(
        "Time of day",
        times,
        index=times.index(wanted_time) if wanted_time in times else 0,
        key="book_time",
    )
    try:
        free = api.free_slots(
            tenant, service_id=services[service_name], on=day.isoformat(), time_of_day=time_of_day
        )
    except ApiError as error:
        st.error(error.message)
        free = []
    if not free:
        st.info("No free slots for that service, date and time of day.")
    else:
        choice = st.selectbox(
            "Free slots",
            range(len(free)),
            format_func=lambda i: f"{local(free[i]['starts_at']):%H:%M} · {free[i]['staff_name']}",
        )
        if st.button("Book this slot", type="primary"):
            slot = free[choice]
            try:
                api.book_enquiry(
                    tenant,
                    enquiry_id,
                    {
                        "staff_id": staff_id,
                        "practitioner_id": slot["staff_id"],
                        "service_id": services[service_name],
                        "starts_at": slot["starts_at"],
                    },
                )
            except ApiError as error:
                st.error(error.message)
            else:
                st.rerun()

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
