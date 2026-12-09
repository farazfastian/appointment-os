"""Streamlit entry point. Run with: uv run streamlit run app/ui/Home.py"""

import streamlit as st

st.set_page_config(page_title="Appointment OS", layout="wide")

st.title("Appointment OS")
st.write(
    "An AI-enabled appointment operations system, demonstrated with synthetic data. "
    "Use the pages in the sidebar:"
)
st.markdown(
    "- **Submit Enquiry**: the public form a customer fills in. "
    "Open it with `?business=<slug>` to pick the business.\n"
    "- **Staff Inbox**: where staff see and work enquiries for the selected business."
)
st.caption("All names, emails and phone numbers are synthetic. Never enter real customer data.")
