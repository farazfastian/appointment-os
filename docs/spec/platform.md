# Platform: foundation, tenancy and audit

Cross-cutting rules: local setup, multi-tenancy (ADR-0006, module `business` and `app/shared/tenancy.py`) and the audit trail (module `governance`). Index: [SPEC.md](../../SPEC.md).

## Stories

Each story is a GitHub Issue. Each Given/When/Then line names the test that proves it. State: **Done** (merged), **Planned**, **Later** (deferred until after the AI phases; this is a learning POC, so only what the AI phases need is built now).

### US-00 Run the app locally with sample data (phase-0) · Done

- Given a fresh clone, when I run `scripts/reset_db.py`, then the database has 2 businesses, each with its services, 3 staff and 10 enquiries. `test_seed_loads_expected_counts`
- Given a seeded database, when I run the seed again, then no rows are duplicated. `test_seed_is_idempotent`
- Given the API is running, when I call `/health`, then it returns `{"status": "ok", "db": "ok"}`. `test_health_ok`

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
