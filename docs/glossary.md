# Glossary

One meaning per term, used the same way in code, docs and the UI. Terms marked *(later)* are defined now so the language stays stable; their tables arrive in the phase shown.

| Term | Meaning | In code |
| --- | --- | --- |
| Business | A clinic, salon or shop using the system; also the tenant. The seed has two: a dental clinic and a hair salon. | `Business` |
| Tenant | One business and everything that belongs to it. Tenants share the database but never see each other's data. | `Business` |
| Tenant-scoped | A table whose rows belong to one tenant through `business_id`, filtered by tenant automatically. Every table except `business`. | `TenantScoped` |
| Current tenant | The business a request acts for, from the `X-Tenant` header (a business slug). Chosen by the Business selector until Phase 6 auth. | `get_tenant()` |
| Vertical | The kind of business (dental, salon). It labels a tenant; it never changes workflow code. | `Business.vertical` |
| Service | Something a business offers and can book, with a duration and an optional price in PKR. | `Service` |
| Staff member | A person who works at one business. Role is generic (practitioner, front_desk, owner); job title is the vertical's word (Dentist, Stylist). | `StaffMember` |
| Customer | A person who contacts a business. The dental UI may say "patient"; the code says customer so it stays generic. | `Customer` |
| Enquiry | One inbound request from a customer, through one channel, before anything is booked. | `Enquiry` |
| Reference | The customer-facing id of an enquiry, e.g. `ENQ-00042`. | `EnquiryRead.reference` |
| Channel | How an enquiry arrived: web_form, phone, email or walk_in. | `EnquiryChannel` |
| Enquiry status | Where an enquiry stands in its workflow. See the diagram below. | `EnquiryStatus` |
| Transition | A move from one enquiry status to another. Only those in the transition table are allowed. | `ALLOWED_TRANSITIONS` (US-07) |
| Converted | Terminal status: the enquiry led to a booked appointment. | `EnquiryStatus.CONVERTED` |
| Close reason | Why an enquiry was closed without converting: no_response, not_suitable, duplicate, spam, other. | `CloseReason` (US-08) |
| Customer matching | Linking a new enquiry to an existing customer of the same business by email ignoring case, or by normalised phone plus the same name ignoring case and spacing. A match leaves the customer's details unchanged. | US-03 |
| Actor | Who did something: a customer, a staff member, the system, or (from Phase 1) the AI. | `Actor`, `ActorType` |
| Acting as | The Slice 1 stand-in for login: the staff member chosen in the inbox sidebar. Replaced by auth in Phase 6. | UI only |
| Audit event | An append-only record of something that happened: who, what, to which record, when, with details. | `AuditEvent` |
| Status history | The ordered audit events for one enquiry's creation and status changes. | derived |
| Synthetic data | Made-up data that describes no real person or business. The only data this project uses. | `data/` |
| Extraction *(later, Phase 1)* | Structured fields the LLM proposes from an enquiry message. A proposal, not a record. | `EnquiryExtraction` |
| Draft *(later, Phase 1)* | A reply written by the LLM that staff must approve, edit or reject before it counts as sent. | `Message` |
| Approval *(later, Phase 1)* | A staff decision on a draft or consequential action, recorded with who and when. | `MessageApproval` |
| AI interaction *(later, Phase 1)* | One logged LLM call: prompt, response, model, tokens, latency, cost. | `AIInteraction` |
| Slot | A 30-minute block of one practitioner's time inside opening hours, pre-made 21 days ahead. Free until an appointment takes it. | `Slot` (US-17) |
| Free slot | A start time where one practitioner has enough back-to-back free blocks for a service (a 45-minute service needs two). | `FreeSlot` (US-17) |
| Slot proposal | One slot the AI proposed for an enquiry after calling `find_free_slots`. Stored as `proposed`; never booked without staff. | `SlotProposal` (US-19) |
| Tool use | The model asks our code to run a named function with arguments; our code checks the request, runs it and sends back the result. The model never runs anything itself. | `propose_with_tools` (US-19) |
| Appointment | A booked visit: one customer, one service, one practitioner, a start and an end. Status `booked` for now; more statuses later. | `Appointment` (US-17) |
| Approved knowledge *(later, Phase 3)* | The business documents the assistant may answer from: services, prices, hours, policies, FAQs. | `KnowledgeDocument` |

## Enquiry status

The transition table in code (`ALLOWED_TRANSITIONS`) is the source of truth; `test_allowed_next_statuses` checks it against this table.

```mermaid
stateDiagram-v2
    [*] --> new: enquiry submitted or logged
    new --> in_review: staff pick it up
    new --> closed: spam or duplicate
    in_review --> awaiting_customer: asked for missing info
    in_review --> contacted: replied to customer
    in_review --> closed: close with reason
    awaiting_customer --> in_review: customer replied
    awaiting_customer --> contacted: replied to customer
    awaiting_customer --> closed: no response
    contacted --> awaiting_customer: needs more info
    contacted --> converted: appointment booked
    contacted --> closed: close with reason
    closed --> in_review: reopen (note required)
    converted --> [*]
```
