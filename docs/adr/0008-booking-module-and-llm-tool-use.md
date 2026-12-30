# ADR-0008 A booking module, and LLM tool use with read-only tools

Status: Accepted (2026-12-16, with US-17). Applies from Phase 2. The tool-use parts are built in US-19 (2026-12-29).

## Context

Phase 2 (intent/phase-2-booking.md) adds minimal booking and has the LLM propose a slot by calling a tool. We need to decide where booking lives and how tool calls stay within ADR-0004 (the LLM proposes, staff decide).

## Decision

- A new module `app/modules/booking/` owns the `slot` and `appointment` tables. Layers become `enquiries > booking > customers | business > governance`: enquiries calls booking's public interface to book and then sets itself converted in the same unit of work. Booking never imports enquiries.
- The gateway (`app/shared/llm/`) gains optional tool definitions and tool-call results in `LLMRequest`/`LLMResponse`, using the OpenAI-compatible `tools` format already supported by Groq. No new dependency.
- Tools given to the model are **read-only** and run by our code for the current tenant only. The model can never call a tool that writes. A proposal is stored as `proposed`; only a staff approval books.
- The tool loop is capped at 3 tool calls per proposal. Every model round is logged without text, through `governance.LoggedLLMClient` (a multi-call companion to `call_llm`), with the number of tool calls it asked for.
- The tool takes a date range, `find_free_slots(service, from_date, to_date, time_of_day)`, at most 7 days (owner's decision, 2026-12-28). With a 3-call cap, a one-day tool could not search "next week"; shaping the tool around the task, not the table, keeps the cap a safety net rather than a limit.
- The loop is pure code (`booking/proposer.py`) taking the tool as a function, so the eval runs the exact app path against the fake calendar.
- The proposed slot is re-checked by deterministic code (free, returned by the tool, right service) before it is stored.

## Consequences

- Students of the code see the smallest real tool-use loop, which Phase 4 grows into an agent.
- Free-tier models vary in tool-calling quality; the eval (US-18) decides which model to use.
- An extra layer in import-linter; booking stays reusable by later phases.
