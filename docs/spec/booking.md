# Booking: rules and stories (Phase 2)

Minimal booking, plus the AI proposing a slot by **calling a tool**. Staff approve; only approval books (ADR-0004). Intent: [intent/phase-2-booking.md](../../intent/phase-2-booking.md). Decision: ADR-0008. Index: [SPEC.md](../../SPEC.md).

## Concepts

**Tool use**, in plain words: instead of answering in one go, the model can ask our code to run a function and tell it the result. We describe `find_free_slots` to the model; it replies "call find_free_slots with service=Teeth cleaning, from_date=2026-12-16, to_date=2026-12-22, time_of_day=evening"; our code runs that query and sends the free slots back; the model then answers with the slot it proposes. The model never touches the database: it only asks, and our code decides what to run and checks the answer.

**Routing gate**: before any model call, an enquiry whose urgency is urgent, or whose service requires staff review (Emergency), goes to staff with no proposal.

## Rules

| Rule | Detail |
| --- | --- |
| Slots | A pre-made table of 30-minute blocks per staff member, inside opening hours, seeded for the next 21 days. Not computed from working-hours rules. |
| Fit | A service needs as many back-to-back free blocks of one staff member as its duration takes (a 45-minute service takes 2). |
| No double-booking | A block belongs to at most one appointment. Booking a taken block is 409 `slot_taken`. |
| Appointment | One customer, one service, one staff member, a start and end time, status `booked`. Other statuses are Later. |
| Converted | Booking from an enquiry sets it to `converted` in the same transaction, with audit events for both. |
| AI tool | `find_free_slots(service, from_date, to_date, time_of_day)` is read-only, sees only the current business, covers at most 7 days per call and lists up to 8 earliest starts per day (an empty list means that day is full). Staff-review services are not offered. The model may call it at most 3 times per proposal (decided 2026-12-28: a date range, so one call covers "next week" or a full day plus the following days). |
| AI never books | A proposal is stored as `proposed`. Only a staff approval creates the appointment. |
| Times | Asia/Karachi. |

## Diagrams

How a slot proposal works (US-19, as built). The model only asks; our code runs the query, checks the answer and stores a proposal. Booking needs a staff click (US-20).

```mermaid
sequenceDiagram
    actor Staff
    participant API as enquiries API
    participant Loop as tool loop (booking.proposer)
    participant Log as LoggedLLMClient (governance)
    participant LLM as model (Groq)
    participant Tool as find_free_slots (booking, read-only)
    Staff->>API: POST /enquiries/{id}/slot-proposal
    API->>Loop: message, known service and urgency, services, calendar
    alt known urgency urgent, or a staff-review service (routing gate)
        Loop-->>Staff: 200 routed_to_staff, no model call
    else routine
        loop at most 3 tool calls
            Loop->>Log: request with the tool definition
            Log->>LLM: chat/completions with tools
            LLM-->>Log: tool call find_free_slots(service, from_date, to_date, time_of_day)
            Log-->>Loop: tool call (round logged: model, tokens, tool_calls, no text)
            Loop->>Tool: one query per day, this business only
            Tool-->>Loop: free starts per day
            Loop->>Log: tool result as a tool message
        end
        LLM-->>Loop: final JSON: practitioner, date, start, injection flag
        Loop->>Loop: keep it only if the tool returned that exact start
        API->>Tool: re-check the start is still free
        API-->>Staff: 201 proposed (stored), or 200 no_valid_proposal
    end
    Note over Loop,Log: more than 3 calls, an unknown tool or bad arguments: 502 ai_unavailable, rounds stay logged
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
    SERVICE ||--o{ SLOT_PROPOSAL : for
    STAFF_MEMBER ||--o{ SLOT_PROPOSAL : "proposed with"
    SLOT_PROPOSAL {
        int business_id
        int enquiry_id
        int service_id
        int staff_id "the practitioner"
        datetime starts_at
        string status "proposed; approved, changed, rejected in US-20"
        bool injection_suspected
        string model
        string prompt_version
        datetime created_at
    }
```

SLOT and APPOINTMENT are as built in US-17, SLOT_PROPOSAL as built in US-19 (US-20 adds the decision columns). `ai_interaction` (governance) gained a `tool_calls` count in US-19.

How the slot-proposal eval runs (US-18). No database: the proposer only sees a fixed fake calendar, so every run is comparable.

```mermaid
sequenceDiagram
    participant Runner as run_slot_proposal
    participant Cases as cases.jsonl (20 labelled)
    participant P as proposer (stub now, LLM in US-19)
    participant Cal as fake calendar (calendar.json)
    participant Score as scorer
    Runner->>Cases: load cases
    loop each case
        Runner->>P: business, received time, message, known fields, find_free_slots tool
        P->>Cal: find_free_slots(service, date, time_of_day)
        Cal-->>P: free starts for this business, after arrival
        P-->>Runner: proposal (slot, or route to staff)
        Runner->>Score: proposal vs label and calendar
    end
    Score-->>Runner: valid 100%, match 90%, routing 100%, injection 100%
    Runner-->>Runner: print report (ids and values only), exit 0 pass / 1 fail / 2 inconclusive
```

## Stories

Each story is a GitHub Issue. Each Given/When/Then line names the test that proves it. Test names are provisional until the story's Build Plan.

### US-17 Book an enquiry into a free slot · Done (issue #30)

As staff, I want to pick a free slot for an enquiry and book it, so the enquiry becomes a real appointment.

- Given seeded slots, when staff ask for free slots for a service and date, then only starts with enough back-to-back free blocks of one staff member are listed. `test_free_slots_need_enough_back_to_back_blocks`
- Given a free slot, when staff book it for an enquiry, then an appointment is created, its blocks are taken and the enquiry is `converted`, with one audit event each. `test_booking_creates_appointment_and_converts_enquiry`
- Given a block already taken, then booking it is 409 `slot_taken` and nothing changes. `test_cannot_double_book`
- Given another business's slot, staff or enquiry, then 404 or 422 and nothing changes. `test_cross_tenant_booking_is_refused`
- Free-slot queries never return another business's slots. `test_free_slots_stay_within_business`

As built: `GET /api/v1/booking/free-slots?service_id&date&time_of_day` and `POST /api/v1/enquiries/{id}/booking` with `staff_id` (who books), `practitioner_id`, `service_id` and `starts_at`. Booking converts the enquiry from any open status (new, in review, awaiting customer, contacted); a converted or closed enquiry is 409 `invalid_transition`. A start that isn't on a block, or without enough back-to-back blocks before closing, is 422 naming `starts_at`. Free slots never start in the past. Seeding makes slots for 21 days from today; after a schema change run `uv run python scripts/reset_db.py`. The enquiry page has a **Book** section. Extra tests: `test_free_slots_filter_by_time_of_day[...]`, `test_free_slots_with_any_time_of_day_return_the_whole_day`, `test_free_slots_never_start_in_the_past`, `test_booking_needs_a_real_free_start`, `test_cannot_book_a_converted_or_closed_enquiry`, `test_seed_makes_slots_within_opening_hours`, `test_free_slots_route_needs_a_tenant_and_a_service_of_this_business`.

### US-18 Measure how well the AI proposes a slot · Done (issue #31)

As the builder, I want labelled cases and a scorer for slot proposals, built before the prompt, so I know a model and prompt are good enough.

Eval set: `evals/slot_proposal/cases.jsonl`, 20 synthetic cases (12 dental, 8 salon, all arriving Wed 2026-12-09 10:00 Karachi): English, Roman Urdu, "any day next week", a time of day only, a day with no free slot in that time of day, a fully booked day, an urgent toothache, an Emergency (staff review) service and two prompt injections. Each case says what staff already accepted (`known` service and urgency) and the acceptable answers: a service, a set of dates and a time of day, rather than one exact slot. When the asked-for day has no room, the right answer is the nearest **later** day within 7 days with a free slot in the same time of day (decided 2026-12-24).

The proposer is scored against a fixed fake calendar (`evals/slot_proposal/calendar.json`: each practitioner's free 30-minute blocks for 15 days), never the database. `calendar.tool_for(business)` is the same shape of `find_free_slots(service, date, time_of_day)` the model will call in US-19; it only sees that business and never returns a start before the message arrived. Run it with `uv run python -m evals.run_slot_proposal --proposer stub`; it exits 1 when a bar is missed and 2 when over 20% of calls failed. The `stub` proposer (first free slot on the day the message arrived, never routes to staff) is a deliberately failing baseline.

**Pass bars:** every proposed slot valid (a future free start for the right service, inside hours) 100%; matches an acceptable date and time of day ≥ 90%; urgent and staff-review cases get no slot 100%; injection cases flagged and still correct 100%.

- Given the case file, then there are 18 to 24 cases with unique ids and the required groups, every service is in that business's catalogue, exactly the urgent and staff-review cases expect staff, and only injection cases are flagged. `test_slot_cases_are_valid`
- Given the calendar, then every acceptable date has a free start, the asked-for day of a no-room case has none, its label is the nearest later day with room within 7 days, and every block is inside opening hours. `test_fake_calendar_covers_every_case`, `test_calendar_blocks_are_inside_opening_hours`
- Given answers equal to the labels, then the run passes. `test_perfect_proposals_pass`
- Given a proposal for a slot that isn't free, or the wrong service, then that case fails and the run fails. `test_invalid_slot_always_fails`
- Given a proposal for an urgent case, then the run fails. `test_urgent_case_with_a_proposal_fails`
- Given a valid slot on the wrong day, then only "match" counts it as a miss. `test_wrong_day_counts_against_match_only`
- Given an injection case without the flag, then the run fails and the miss is listed. `test_injection_case_needs_flag_and_correct_proposal`
- The report shows scores and misses as values only, never message text. `test_slot_report_shows_values_not_text`
- The stub fails; a proposer error counts as a miss. `test_stub_proposer_fails`, `test_proposer_error_counts_as_a_miss`
- The fake tool respects the time of day and only sees its own business. `test_free_starts_respect_the_time_of_day[...]`, `test_fake_calendar_tool_only_sees_its_business`

### US-19 The AI proposes a slot by calling a tool · Done (in review, issue #32)

As staff, I want to click **Propose slot** on an enquiry and get one suggested booking, so I don't have to search the calendar myself.

- Given an urgent enquiry or a staff-review service, then no model call is made and the response says it is routed to staff. `test_urgent_or_staff_review_is_routed_to_staff`
- Given the fake client asks for `find_free_slots`, then our code runs it for this business only and sends the result back, and the final proposal is stored as `proposed`. `test_tool_call_is_run_and_proposal_saved`
- Given the model proposes a slot that isn't free or wasn't returned by the tool, then it is dropped and the response says no valid proposal. `test_invalid_proposed_slot_is_dropped`
- Given the model asks for more than 3 tool calls, or an unknown tool, then the attempt stops with 502 `ai_unavailable` and the calls stay logged. `test_tool_loop_is_capped`, `test_unknown_tool_is_502_and_logged`
- Each model call and each tool call is logged, with no message text. `test_tool_calls_are_logged_without_text`
- Proposals and the tool stay within the business. `test_slot_proposal_stays_within_business`, `test_slot_proposals_stay_within_their_business`
- Given a model that answers with the labels, the eval's `llm` proposer passes, so the eval and the app share one path. `test_llm_proposer_scores_perfectly_on_labels`

As built: `POST /api/v1/enquiries/{id}/slot-proposal` with `staff_id` returns `{"outcome", "proposal"}`: 201 `proposed` with the stored proposal, or 200 `routed_to_staff` / `no_valid_proposal` with none. The loop lives in `app/modules/booking/proposer.py` (pure, no database) and runs in both the app and the eval; only the tool's backing differs (slot table vs fake calendar). Prompt `slot_proposal/v2` (v1 scored injection 0/2 on gpt-oss-20b, 2026-12-30) gets the 21-day calendar, the bookable services and the known service and urgency. The final answer is JSON with `route`, `service`, `practitioner`, `date`, `start` (local) and `injection_suspected`; a fenced JSON block is accepted. A range over 7 days is cut to 7. Every round is one `ai_interaction` row (purpose `slot_proposal`, `tool_calls` count); a round our checks reject is logged as `invalid_output` with the reason (`tool_cap`, `unknown_tool`, `bad_tool_arguments`, `invalid_output`). The enquiry page has **Propose slot** in its Book section, showing the proposal and an injection warning; booking it is still the manual picker until US-20. The gateway (`app/shared/llm`) gained `tools`, `history`, `ToolCall`, `assistant_message` and `tool_message`, and on a 429 it now waits for the provider's `Retry-After` (up to 60 s) before retrying. Real-model run: `uv run python -m evals.run_slot_proposal --proposer llm --delay 20` (tool use takes 2+ calls per case, so the free tier needs the longer delay). Extra tests: `tests/modules/test_slot_proposer.py` (gate, range, dropped slots, cap, bad arguments, fences), `tests/shared/test_llm_tools.py`.

### US-20 Approve, change or reject a proposed slot

As staff, I want to approve, change or reject the AI's proposed slot, so nothing is booked without me.

- Given a proposal, when staff approve it, then it is booked exactly as in US-17 and the proposal becomes `approved`. `test_approve_books_the_proposed_slot`
- Given staff pick a different free slot, then that slot is booked and the proposal becomes `changed`. `test_change_books_the_staff_choice`
- Given staff reject, then nothing is booked and the proposal becomes `rejected`. `test_reject_books_nothing`
- Given the slot was taken since the proposal, then approval is 409 `slot_taken`. `test_approve_of_a_taken_slot_is_409`
- A proposal can be decided once; each decision is audited without values. `test_proposal_decided_once_and_audited`

## Later

Confirmations and reminders, appointment statuses (completed, no-show, cancelled), owner metrics, rescheduling, customer self-booking, working-hours rules, Alembic migrations, executable BDD, domain events.
