# Architecture

A modular monolith (ADR-0001): one FastAPI backend, one Streamlit UI that calls it over HTTP (ADR-0003), one SQLite database (ADR-0002), shared by all tenants with isolation enforced in one place (ADR-0006).

## Containers

```mermaid
flowchart LR
    customer([Customer]) --> form[Streamlit: Submit Enquiry]
    staff([Staff]) --> inbox[Streamlit: Staff Inbox]
    form -->|HTTP + X-Tenant| api[FastAPI backend]
    inbox -->|HTTP + X-Tenant| api
    api --> db[(SQLite)]
    api -->|OpenAI-compatible HTTP, ADR-0007| llm[LLM provider: Gemini free tier]
```

## Layers inside the backend

| Layer | Where | Rules |
| --- | --- | --- |
| Presentation | `app/ui/` | Calls the API through `api_client.py` only |
| HTTP | `app/main.py`, `app/api/`, each module's `api.py` | Resolves the tenant, opens one session per request, commits writes, maps errors to one format |
| Business logic | each module's `service.py` | Flushes, never commits; returns Pydantic schemas, never ORM objects |
| Data access | each module's `repository.py` | The only code that queries tables; never filters by tenant by hand |
| Infrastructure | `app/shared/` | Database, tenancy hooks, clock, errors, LLM gateway (`llm/`); imports no module |

## Modules

| Module | Purpose | Public interface (`__init__.py`) | Owns tables | May depend on |
| --- | --- | --- | --- | --- |
| `enquiries` | Capture, inbox, status workflow, AI suggestions (proposals only), booking an enquiry (calls booking, then converts) | `create_enquiry`, `list_enquiries`, `status_counts`, schemas and enums | `enquiry`, `enquiry_suggestion` | booking, customers, business, governance |
| `booking` *(Phase 2, ADR-0008)* | Practitioners' 30-minute slots and appointments; AI slot proposals by tool use (US-19), stored as proposals only | `generate_slots`, `has_slots`, `find_free_slots`, `book_slot`, `appointment_for_enquiry`, `propose_slot`, `propose_with_tools`, `latest_proposal_for_enquiry`, schemas | `slot`, `appointment`, `slot_proposal` | business, governance |
| `customers` | People who contact a business | `create_customer`, `get_customers`, `CustomerRead` | `customer` | governance |
| `business` | Tenants, services, staff | `get_active_business_by_slug`, `list_services`, `get_service`, `list_staff`, schemas | `business`, `service`, `staff_member` | governance |
| `governance` | Append-only audit trail and LLM call log | `record_audit_event`, `list_events_for`, `Actor`, `call_llm`, `list_ai_interactions_for` | `audit_event`, `ai_interaction` | nothing (uses `app/shared/llm`) |

```mermaid
flowchart LR
    enquiries --> customers
    enquiries --> business
    enquiries --> booking
    enquiries --> governance
    booking --> business
    booking --> governance
    customers --> governance
    business --> governance
```

Arrows are allowed dependencies, enforced by `import-linter` (`uv run lint-imports`). A new arrow needs an ADR. Foreign keys across modules are allowed for integrity; queries across modules are not, so data from another module comes through its service.

## Tenancy

See ADR-0006. In short: `X-Tenant` header, then `get_tenant()` sets the tenant on the request's session, then SQLAlchemy hooks scope every ORM query and stamp every insert, and composite foreign keys stop cross-tenant links at the database.

## Transactions

One unit of work per request (`app/api/deps.py:get_db`). Routes that write call `commit()` once at the end; anything else rolls back. An enquiry and its audit event are saved together or not at all.

## Threats (short note)

Phase 1 sends customer text to an LLM. AI-specific threats and their controls are tracked in `docs/ai-risk-register.md` (AI-01 to AI-06), with prompt injection handled as described in `docs/spec/assistant.md` (US-15). What leaves the system: the business name, its service names, the enquiry's received time and the message text; never the customer's name or contact details. The full threat model is hardened in Phase 6. Other threats and their controls:

| Threat | Control now |
| --- | --- |
| One tenant reads or changes another's data | Session hooks, composite FKs, 404 for other tenants' ids, `tests/test_tenancy.py` |
| Anyone can pick any tenant in the UI | Known stand-in until Phase 6 auth; synthetic data only |
| Staff identity is self-declared ("Acting as") | Known stand-in until Phase 6; audit records the declared actor |
| Secrets committed | `.env` git-ignored, gitleaks in pre-commit and CI |
| Malformed or oversized input | Pydantic validation with length limits; unknown fields rejected |
