# ADR-0004 The LLM is never the system of record or the controller

Status: Accepted (2026-12-08). Applies from Phase 1.

## Context

LLM output is probabilistic and can be wrong, manipulated by prompt injection, or confidently invented. The business needs records it can trust and actions it can trace.

## Decision

The LLM only proposes: extractions, classifications, drafts and suggested next actions. Its output is validated with Pydantic and stored as a proposal (`EnquiryExtraction`, draft `Message`), never written straight onto business records. Deterministic code owns validation, availability, booking, status transitions, reminders and permissions. Any consequential action needs staff approval in early phases. The model only ever sees data from the current tenant (ADR-0006). Every LLM call goes through `app/shared/llm/` and is logged as an `AIInteraction` plus an `AuditEvent`. LLM features are built eval-first: labelled cases and a pass threshold come before the prompt.

## Consequences

Slower than letting the model act, but every outcome is explainable and reversible, and the model can be swapped without touching business rules. Slice 1 has no LLM, but its status workflow and audit trail are the controls Phase 1 plugs into.
