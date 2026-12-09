# Appointment OS: specification

An AI-enabled appointment operations system for appointment-based service businesses. It turns inbound enquiries into confirmed appointments, reduces missed follow-ups and no-shows, and gives the owner operational visibility, with a complete audit trail. It is not a generic "AI receptionist".

Demonstrated with synthetic data for two tenants: **Bright Smile Dental** (dental) and **Glow Hair Studio** (salon). Region: Pakistan (Asia/Karachi time, prices in whole PKR, +92 phone numbers).

See `docs/delivery-roadmap.md` for phases and `docs/architecture.md` for structure.

## Product rules

- Multi-tenant from day one: every business's data is isolated (ADR-0006).
- The LLM proposes; deterministic code and staff decide (ADR-0004).
- No customer message is sent without staff approval in early phases.
- Every consequential action writes an audit event in the same transaction.
- Synthetic data only. No real patient, customer, medical or financial data.

## Enquiry status workflow

| From | Allowed next statuses | Rule |
| --- | --- | --- |
| new | in_review, closed | Every enquiry starts here |
| in_review | awaiting_customer, contacted, closed | Staff are looking at it |
| awaiting_customer | in_review, contacted, closed | We asked the customer for missing information |
| contacted | awaiting_customer, converted, closed | Staff have replied to the customer |
| converted | none | Terminal; set manually in Slice 1, by booking from Phase 2 |
| closed | in_review | Reopen only, with a required note |

Closing requires a reason: no_response, not_suitable, duplicate, spam or other. Setting the same status again is rejected.

## Validation on submission

- `full_name`: required, 2 to 120 characters after trimming.
- At least one of `email` or `phone`.
- `email`: valid format, stored lower-case.
- `phone`: spaces, dashes and brackets stripped, then stored in international form (`+923001234567`). Pakistani mobiles as 03xx xxxxxxx or +92 3xx xxxxxxx; other countries as + and 8 to 15 digits. Pakistani landlines are not accepted.
- `message`: required, 10 to 2,000 characters.
- `preferred_service_id`: optional; must be an active service of this business.
- `preferred_date`: optional; today or later in the business timezone, at most 180 days ahead.
- Every validation error names its field in `fields`, and the form shows each message under that field.
- `preferred_time_of_day`: optional; morning, afternoon, evening or any.
- The public form always records channel `web_form`; unknown fields are rejected.

## Slice 1 stories and acceptance criteria

Each story is a GitHub Issue. Each Given/When/Then line names the test that proves it. State: **Done** (merged or in the open PR), **Planned**, **Later** (deferred until after the AI phases; this is a learning POC, so only what Phase 1 needs is built now).

### US-00 Run the app locally with sample data (phase-0) · Done

- Given a fresh clone, when I run `scripts/reset_db.py`, then the database has 2 businesses, each with its services, 3 staff and 10 enquiries. `test_seed_loads_expected_counts`
- Given a seeded database, when I run the seed again, then no rows are duplicated. `test_seed_is_idempotent`
- Given the API is running, when I call `/health`, then it returns `{"status": "ok", "db": "ok"}`. `test_health_ok`

### US-01 Submit an enquiry · Done

- Given valid name, email and message, when I submit, then I get a reference number and the enquiry is stored with status `new` and channel `web_form`. `test_create_enquiry_valid`, `test_post_enquiry_returns_201`
- Given a service, preferred date and time of day, when I submit, then they are stored on the enquiry. `test_create_enquiry_with_preferences`

### US-02 Get clear errors on bad input · Done

- Given neither email nor phone, when I submit, then I get a 422 saying one contact method is required. `test_requires_email_or_phone`
- Given a malformed email, an invalid phone, or a message under 10 characters, then the error names the field. `test_field_validation[...]`, `test_normalises_valid_numbers`, `test_rejects_invalid_numbers`
- Given a preferred date in the past or more than 180 days ahead, then it is rejected; "today" is the business's date, not UTC. `test_preferred_date_window`, `test_preferred_date_uses_business_timezone`, `test_rule_errors_name_the_field`
- Given an inactive, unknown or other business's service id, then it is rejected. `test_rejects_unknown_service`, `test_rejects_inactive_service`, `test_rejects_other_business_service`

### US-03 Recognise a returning customer · Done

- Given a customer with `a@example.com`, when an enquiry arrives with `A@Example.com`, then it links to that customer. `test_match_by_email_case_insensitive`
- Given no email match but the same phone in another format and the same name, then it links by phone; given the same phone but a different name, then a new customer is created. `test_match_by_phone_and_name`, `test_same_phone_different_name_creates_customer`
- Given no match, then a new customer is created. `test_creates_customer_when_no_match`
- Given a match, then the customer's stored details are not changed by the new enquiry. `test_matched_customer_details_not_overwritten`
- Given the same email in another business, then a new customer is created; matching never crosses businesses. `test_customer_matching_stays_within_business`
- Given a match or a new customer, then the audit trail records `customer.matched` (with `matched_by`) or `customer.created`, with no names or contacts. `test_match_is_audited_without_personal_data`

### US-04 See new enquiries in the inbox · Done

- Given several enquiries, when I open the inbox, then they are listed newest first. `test_list_enquiries_newest_first`
- Given enquiries in several statuses, then the header shows the count for each status. `test_status_counts`

### US-05 Filter the inbox · Later

- Given mixed statuses, when I filter by `new`, then only new ones are returned. `test_filter_by_status`
- Given mixed channels, when I filter by `phone`, then only phone ones are returned. `test_filter_by_channel`

### US-06 Read an enquiry in full · Done

- Given an enquiry, when I open it, then I see the customer's name and contact details, the message and preferences. `test_enquiry_detail_shows_customer_and_message`
- Given an enquiry that changed status twice, when I open it, then I see three history entries in order, each with actor and time. `test_enquiry_detail_includes_history`
- Given an id that doesn't exist, or belongs to another business, then 404. `test_get_missing_enquiry_404`, `test_cross_tenant_get_404`

### US-07 Move an enquiry through its workflow · Done (slim)

- Given an enquiry in `new`, when I move it to `in_review`, then its status and `status_changed_at` update. `test_change_status_allowed`
- Given any status, then the control offers only the allowed next statuses. `test_allowed_next_statuses[...]`
- Given a move not in the transition table, then 409 and nothing is written. `test_disallowed_change_409_and_nothing_written`
- Given a staff id from another business, then 422 naming `staff_id`; given an enquiry of another business, then 404. `test_status_change_needs_staff_of_this_business`, `test_cross_tenant_status_change_404`
- Each change writes one `enquiry.status_changed` audit event with `from`, `to` and the staff actor. `test_enquiry_detail_includes_history`
- Not yet: close reasons and reopen notes (moved to US-08).

### US-08 Stop invalid status changes · Later (the transition table itself is enforced by US-07)

- Given every pair not in the transition table, when a change is attempted, then 409 and nothing is written. `test_disallowed_transitions[...]`
- Close without a reason fails; reopen without a note fails; converted is terminal. `test_close_requires_reason`, `test_reopen_requires_note`, `test_converted_is_terminal`

### US-09 Log a phone or walk-in enquiry · Later

- Given I act as Receptionist, when I log a phone enquiry, then it has channel `phone` and the audit actor is me. `test_staff_logged_enquiry_channel_and_actor`
- Given the public form, when another channel is sent, then it is rejected. `test_public_form_forces_web_form`

### US-10 Keep an audit trail · Partly done; rest Later

- Given a new enquiry, then one `enquiry.created` event exists with the right actor. `test_create_writes_audit_event` (done)
- Given a status change, then one `enquiry.status_changed` event records from, to, actor, note and reason. `test_status_change_writes_audit_event`
- Given a failed change, then no audit event is written. `test_failed_change_writes_no_audit`
- The audit repository offers no update or delete. `test_audit_repository_is_append_only`

### US-11 Work in the right business (phase-0) · Done

- Given two businesses, then the selector lists both, and each shows only its own staff and services. `test_list_businesses`, `test_staff_list_scoped_to_tenant`, `test_services_scoped_to_tenant`
- Given the link `?business=glow-hair-studio`, when I submit, then the enquiry belongs to that business. `test_create_enquiry_uses_header_tenant`
- Given no `X-Tenant`, or an unknown slug, then 400 or 404. `test_missing_tenant_400`, `test_unknown_tenant_404`

### US-12 Keep each business's data private (phase-0) · Done (core), more with US-06/07

- Tenant A never sees tenant B rows in lists or counts. `test_list_never_returns_other_tenant`, `test_counts_scoped`, `test_session_sees_only_its_tenant`
- Loading tenant B's record by id from tenant A returns nothing. `test_get_by_id_from_other_tenant_returns_none`
- Rows from another tenant are rejected by the session hook and by the composite foreign key. `test_insert_for_other_tenant_rejected`, `test_composite_fk_blocks_raw_cross_tenant_link`
- The same email at both businesses makes two customers. `test_same_email_two_tenants_two_customers`
- Every model except Business is tenant-scoped; a query with no tenant raises. `test_all_models_tenant_scoped`, `test_query_without_tenant_raises`
