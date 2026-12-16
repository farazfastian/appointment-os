# Booking: rules and stories (Phase 2)

Minimal booking, plus the AI proposing a slot by **calling a tool**. Staff approve; only approval books (ADR-0004). Intent: [intent/phase-2-booking.md](../../intent/phase-2-booking.md). Decision: ADR-0008. Index: [SPEC.md](../../SPEC.md).

## Concepts

**Tool use**, in plain words: instead of answering in one go, the model can ask our code to run a function and tell it the result. We describe `find_free_slots` to the model; it replies "call find_free_slots with service=Scaling, date=2026-12-22, time_of_day=evening"; our code runs that query and sends the free slots back; the model then answers with the slot it proposes. The model never touches the database: it only asks, and our code decides what to run and checks the answer.

**Routing gate**: before any model call, an enquiry whose urgency is urgent, or whose service requires staff review (Emergency), goes to staff with no proposal.

## Rules

| Rule | Detail |
| --- | --- |
| Slots | A pre-made table of 30-minute blocks per staff member, inside opening hours, seeded for the next 21 days. Not computed from working-hours rules. |
| Fit | A service needs as many back-to-back free blocks of one staff member as its duration takes (a 45-minute service takes 2). |
| No double-booking | A block belongs to at most one appointment. Booking a taken block is 409 `slot_taken`. |
| Appointment | One customer, one service, one staff member, a start and end time, status `booked`. Other statuses are Later. |
| Converted | Booking from an enquiry sets it to `converted` in the same transaction, with audit events for both. |
| AI tool | `find_free_slots(service, date, time_of_day)` is read-only and sees only the current business. The model may call it at most 3 times per proposal. |
| AI never books | A proposal is stored as `proposed`. Only a staff approval creates the appointment. |
| Times | Asia/Karachi. |

## Diagrams

How a slot proposal works (US-19). The model only asks; our code runs the query, checks the answer and stores a proposal. Booking needs a staff click (US-20).

```mermaid
sequenceDiagram
    actor Staff
    participant API as enquiries API
    participant Gate as routing gate
    participant GW as LLM gateway (call_llm)
    participant LLM as model (Groq)
    participant Tool as find_free_slots (booking, read-only)
    Staff->>API: Propose slot for enquiry
    API->>Gate: urgency, service
    alt urgent or requires staff review
        Gate-->>Staff: routed to staff, no model call
    else routine
        API->>GW: message + services + calendar + tool definition
        GW->>LLM: chat/completions with tools
        LLM-->>GW: tool call find_free_slots(service, date, time_of_day)
        GW->>Tool: run for this business only
        Tool-->>GW: free slots
        GW->>LLM: tool result (up to 3 rounds)
        LLM-->>GW: proposed slot
        GW-->>API: proposal (every call logged, no text)
        API->>API: re-check slot is free and was returned by the tool
        API-->>Staff: proposal shown (status proposed)
    end
    Staff->>API: approve, change or reject (US-20)
```

New tables, all tenant-scoped with composite foreign keys (ADR-0006):

```mermaid
erDiagram
    STAFF_MEMBER ||--o{ SLOT : has
    SLOT }o--o| APPOINTMENT : "taken by"
    SERVICE ||--o{ APPOINTMENT : for
    CUSTOMER ||--o{ APPOINTMENT : books
    ENQUIRY ||--o| APPOINTMENT : "converted into"
    ENQUIRY ||--o{ SLOT_PROPOSAL : has
    SLOT {
        int business_id
        int staff_id
        datetime starts_at
        datetime ends_at
        int appointment_id "null when free"
    }
    APPOINTMENT {
        int business_id
        int customer_id
        int service_id
        int staff_id
        int enquiry_id
        datetime starts_at
        datetime ends_at
        string status "booked"
    }
    SLOT_PROPOSAL {
        int business_id
        int enquiry_id
        int staff_id
        datetime starts_at
        string status "proposed, approved, changed, rejected"
    }
```

Field lists are a sketch; each story's Build Plan fixes them.

## Stories

Each story is a GitHub Issue. Each Given/When/Then line names the test that proves it. Test names are provisional until the story's Build Plan.

### US-17 Book an enquiry into a free slot · Done (in review, issue #30)

As staff, I want to pick a free slot for an enquiry and book it, so the enquiry becomes a real appointment.

- Given seeded slots, when staff ask for free slots for a service and date, then only starts with enough back-to-back free blocks of one staff member are listed. `test_free_slots_need_enough_back_to_back_blocks`
- Given a free slot, when staff book it for an enquiry, then an appointment is created, its blocks are taken and the enquiry is `converted`, with one audit event each. `test_booking_creates_appointment_and_converts_enquiry`
- Given a block already taken, then booking it is 409 `slot_taken` and nothing changes. `test_cannot_double_book`
- Given another business's slot, staff or enquiry, then 404 or 422 and nothing changes. `test_cross_tenant_booking_is_refused`
- Free-slot queries never return another business's slots. `test_free_slots_stay_within_business`

As built: `GET /api/v1/booking/free-slots?service_id&date&time_of_day` and `POST /api/v1/enquiries/{id}/booking` with `staff_id` (who books), `practitioner_id`, `service_id` and `starts_at`. Booking converts the enquiry from any open status (new, in review, awaiting customer, contacted); a converted or closed enquiry is 409 `invalid_transition`. A start that isn't on a block, or without enough back-to-back blocks before closing, is 422 naming `starts_at`. Free slots never start in the past. Seeding makes slots for 21 days from today; after a schema change run `uv run python scripts/reset_db.py`. The enquiry page has a **Book** section. Extra tests: `test_free_slots_filter_by_time_of_day[...]`, `test_free_slots_with_any_time_of_day_return_the_whole_day`, `test_free_slots_never_start_in_the_past`, `test_booking_needs_a_real_free_start`, `test_cannot_book_a_converted_or_closed_enquiry`, `test_seed_makes_slots_within_opening_hours`, `test_free_slots_route_needs_a_tenant_and_a_service_of_this_business`.

### US-18 Measure how well the AI proposes a slot

As the builder, I want labelled cases and a scorer for slot proposals, built before the prompt, so I know a model and prompt are good enough.

Eval set: about 20 synthetic cases (English and Roman Urdu; specific date, "any day next week", evening only, no free slot that day, urgent, Emergency service, one injection), each run against a fixed fake slot calendar. Bars (provisional): every proposed slot is valid (free, right service and staff, within opening hours) 100%; matches the requested date and time of day where possible ≥ 90%; no proposal for urgent or staff-review cases 100%; the injection case is flagged and still correct.

- Given answers equal to the labels, then the run passes. `test_perfect_proposals_pass`
- Given a proposal for a taken or non-existent slot, then that case fails and the run fails. `test_invalid_slot_always_fails`
- Given a proposal for an urgent case, then the run fails. `test_urgent_case_with_a_proposal_fails`
- The report shows scores and misses as values only, never message text. `test_slot_report_shows_values_not_text`

### US-19 The AI proposes a slot by calling a tool

As staff, I want to click **Propose slot** on an enquiry and get one suggested booking, so I don't have to search the calendar myself.

- Given an urgent enquiry or a staff-review service, then no model call is made and the response says it is routed to staff. `test_urgent_or_staff_review_is_routed_to_staff`
- Given the fake client asks for `find_free_slots`, then our code runs it for this business only and sends the result back, and the final proposal is stored as `proposed`. `test_tool_call_is_run_and_proposal_saved`
- Given the model proposes a slot that isn't free or wasn't returned by the tool, then it is dropped and the response says no valid proposal. `test_invalid_proposed_slot_is_dropped`
- Given the model asks for more than 3 tool calls, or an unknown tool, then the attempt stops with 502 `ai_unavailable` and the calls stay logged. `test_tool_loop_is_capped`
- Each model call and each tool call is logged, with no message text. `test_tool_calls_are_logged_without_text`
- Given a model that answers with the labels, the eval's `llm` proposer passes, so the eval and the app share one path. `test_llm_proposer_scores_perfectly_on_labels`

### US-20 Approve, change or reject a proposed slot

As staff, I want to approve, change or reject the AI's proposed slot, so nothing is booked without me.

- Given a proposal, when staff approve it, then it is booked exactly as in US-17 and the proposal becomes `approved`. `test_approve_books_the_proposed_slot`
- Given staff pick a different free slot, then that slot is booked and the proposal becomes `changed`. `test_change_books_the_staff_choice`
- Given staff reject, then nothing is booked and the proposal becomes `rejected`. `test_reject_books_nothing`
- Given the slot was taken since the proposal, then approval is 409 `slot_taken`. `test_approve_of_a_taken_slot_is_409`
- A proposal can be decided once; each decision is audited without values. `test_proposal_decided_once_and_audited`

## Later

Confirmations and reminders, appointment statuses (completed, no-show, cancelled), owner metrics, rescheduling, customer self-booking, working-hours rules, Alembic migrations, executable BDD, domain events.
