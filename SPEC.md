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

## Where the rules and stories live

`SPEC.md` is the index. Each module's rules and user stories live in `docs/spec/<module>.md`. A story's spec file changes in the same PR as its code.

| Spec | Covers | Stories |
| --- | --- | --- |
| [enquiries](docs/spec/enquiries.md) | Status workflow, submission validation, inbox, detail page | US-01, US-02, US-04 to US-09 |
| [customers](docs/spec/customers.md) | Returning-customer matching | US-03 |
| [platform](docs/spec/platform.md) | Local setup, tenancy and privacy, audit trail | US-00, US-10, US-11, US-12 |
| [assistant](docs/spec/assistant.md) | AI field suggestions, extraction eval set (Phase 1) | US-13 to US-16 |
| [booking](docs/spec/booking.md) | Slots, booking, AI slot proposal by tool use (Phase 2) | US-17 to US-20 |

## Story index

| Story | Title | Spec | State |
| --- | --- | --- | --- |
| US-00 | Run the app locally with sample data | [platform](docs/spec/platform.md) | Done |
| US-01 | Submit an enquiry | [enquiries](docs/spec/enquiries.md) | Done |
| US-02 | Get clear errors on bad input | [enquiries](docs/spec/enquiries.md) | Done |
| US-03 | Recognise a returning customer | [customers](docs/spec/customers.md) | Done |
| US-04 | See new enquiries in the inbox | [enquiries](docs/spec/enquiries.md) | Done |
| US-05 | Filter the inbox | [enquiries](docs/spec/enquiries.md) | Later |
| US-06 | Read an enquiry in full | [enquiries](docs/spec/enquiries.md) | Done |
| US-07 | Move an enquiry through its workflow | [enquiries](docs/spec/enquiries.md) | Done (slim) |
| US-08 | Stop invalid status changes | [enquiries](docs/spec/enquiries.md) | Later (the transition table itself is enforced by US-07) |
| US-09 | Log a phone or walk-in enquiry | [enquiries](docs/spec/enquiries.md) | Later |
| US-10 | Keep an audit trail | [platform](docs/spec/platform.md) | Partly done; rest Later |
| US-11 | Work in the right business | [platform](docs/spec/platform.md) | Done |
| US-12 | Keep each business's data private | [platform](docs/spec/platform.md) | Done (core), more with US-06/07 |
| US-13 | Measure how well the AI extracts enquiry fields | [assistant](docs/spec/assistant.md) | Done |
| US-14 | Call any LLM provider through one logged gateway | [assistant](docs/spec/assistant.md) | Done |
| US-15 | Suggest fields for an enquiry | [assistant](docs/spec/assistant.md) | Done |
| US-16 | Accept, edit or reject a suggestion | [assistant](docs/spec/assistant.md) | Done |
| US-17 | Book an enquiry into a free slot | [booking](docs/spec/booking.md) | Done (in review) |
| US-18 | Measure how well the AI proposes a slot | [booking](docs/spec/booking.md) | Planned |
| US-19 | The AI proposes a slot by calling a tool | [booking](docs/spec/booking.md) | Planned |
| US-20 | Approve, change or reject a proposed slot | [booking](docs/spec/booking.md) | Planned |
