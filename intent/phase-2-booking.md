# Phase 2: Booking with AI tool use
Author: Faraz · Status: accepted · Date: 2026-12-16

## Problem
An enquiry now gets AI-suggested fields, but nothing gets booked: staff still turn "wants a scaling next Tuesday evening" into an appointment by hand. For learning, Phase 1 taught a single LLM call checked by evals. The next step on Anthropic's "Building effective agents" ladder is **tool use**: the model calls our functions to look things up and proposes an action, rather than only filling in fields.

## Proposed outcome
Staff can book a free slot by hand, with no double-booking, and booking marks the enquiry converted. On top of that, the AI proposes one specific booking from an enquiry. It calls a tool such as `find_free_slots(service, date, time_of_day)`, reads the free slots it gets back, and suggests a slot that fits what the customer asked for. Staff approve, change or reject it; only approval creates the appointment. An eval set checks that proposed slots are free, match the service and requested date, and fall within opening hours. A simple routing gate comes first: urgent enquiries, and services marked "requires staff review", go straight to staff with no slot proposed; routine ones get an AI proposal. The gate uses the urgency the AI already extracts, and the eval checks that no urgent case gets an AI proposal.

## Affected users and systems
- Front-desk staff, who approve the proposed booking on the enquiry page.
- Enquiries (become converted), business (services and staff), a minimal slots and booking area, and the LLM gateway (now with tool calls).

## Constraints
- A learning POC: minimal booking, just enough for the AI to have something real to call.
- The AI proposes, staff decide (ADR-0004). The tool only reads; booking happens on a staff click.
- Eval-first: labelled cases and a pass threshold before the prompt, as in Phase 1.
- Multi-tenant: a tool call only ever sees the current business's slots. No double-booking.
- Times in Asia/Karachi. Synthetic data only. No message is sent to customers.

## Out of scope (Later)
- Confirmations and reminders, appointment statuses beyond booked, owner metrics.
- Customer self-booking, rescheduling, working-hours rules beyond pre-made slots.
- Alembic migrations, executable BDD (pytest-bdd), domain events.
- An agent loop (many tool calls deciding by itself): that is Phase 4.

## Open questions
None. Decided 2026-12-16: slots are a simple pre-made table per staff member, not computed from working hours; routing is a gate inside the tool-use work, not a separate feature.
