# Delivery roadmap

Approved order (2026-12-08). Booking comes before RAG because it is the core loop; documents come later because they sit off that loop; governance is built into every phase, and Phase 6 hardens it. Each phase starts with a plan that reviews the practices schedule below and proposes what that phase adds.

| Phase | Scope |
| --- | --- |
| 0 | Foundation and value case |
| 1 | Enquiry capture and LLM assistant, plus an extraction eval set and basic prompt-injection handling |
| 2 | Booking and workflow automation |
| 3 | Knowledge assistant / RAG |
| 4 | Follow-up, retention and bounded agent |
| 5 | Document intelligence |
| 6 | Governance, observability and production readiness (hardens what earlier phases built) |
| 7 | Multi-agent orchestration, only if there is a clear need |

## Current milestone: Phase 0 and Slice 1 (`v0.1.0`)

Delivered as a walking skeleton first, then one small PR per story (see `SPEC.md` and `docs/spec/`).

| Step | Stories | State |
| --- | --- | --- |
| Walking skeleton | US-00, US-01, US-04, US-11, US-12 (core) | Done |
| Validation | US-02 | Done |
| Returning customers | US-03 | Done |
| Enquiry detail and basic status change | US-06, US-07 (slim) | Done |
| SPEC split by module | | Done |
| Phase 1: extraction eval set | US-13 | Done |
| Phase 1: LLM gateway | US-14 | Done |
| Phase 1: suggest fields | US-15 | Done |
| Phase 1: accept, edit or reject | US-16 | Done |
| Phase 1: prompt v3 and a passing eval run on a real model | US-15b | Done (PASS on Groq gpt-oss-20b, 2026-12-16) |
| Phase 2: book an enquiry into a free slot | US-17 | Done |
| Phase 2: slot-proposal eval set | US-18 | Done |
| Phase 2: AI proposes a slot by tool use | US-19 | In review |
| Phase 2: approve, change or reject a proposed slot | US-20 | Planned |

**Later** (deferred on 2026-12-09: this is a learning POC, so only what the AI phases need is built now): inbox filters (US-05), close reasons and reopen notes (US-08), staff-logged phone and walk-in enquiries (US-09), audit trail views and the remaining audit tests (US-10).

## Practices schedule

The principle: lay the right foundation now, and add each practice in the phase whose feature needs it.

| Practice | When |
| --- | --- |
| User stories with Given/When/Then, TDD, ADRs, glossary | Now |
| Multi-tenancy, module boundaries (import-linter), one transaction per request | Now |
| CI, pre-commit, secret scanning, PR template | Now |
| Lightweight BDD (Given/When/Then mirrored in test names) | Now |
| Eval-driven development, prompt versioning, structured logs, full threat model, privacy doc | Phase 1 |
| Split `SPEC.md` by module (`SPEC.md` becomes an index; `docs/spec/<module>.md` holds each module's rules and stories) | Done (start of Phase 1) |
| Executable BDD (`pytest-bdd`), domain events, Alembic | Phase 2 |
| RAG eval set with cross-tenant cases | Phase 3 |
| Agent tool permissions and action log tests | Phase 4 |
| Coverage gate, property-based tests, API contract snapshot, Dependabot, changelog, issue templates | When a concrete need appears |
| Auth and RBAC, observability dashboards, accessibility, load testing, mutation testing, SBOM | Phase 6 |
| Microservices, event sourcing, Kubernetes | Not planned |
