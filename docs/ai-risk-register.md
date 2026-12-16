# AI risk register (stub)

Slice 1 has no AI, so this file sets up the format and lists the risks we already expect. Phase 1 assesses each one, adds the mitigation and links the eval or test that proves it. Each later phase adds its own rows before any AI feature ships.

Likelihood and impact are Low, Medium or High. A risk is **Open** until its mitigation is built and tested, then **Mitigated**; a risk we choose to live with is **Accepted**, with the reason written down.

| ID | Risk | Phase | Likelihood | Impact | Mitigation | Proven by | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AI-01 | Extraction gets the service, date or contact details wrong | 1 | Medium | Medium | Proposal only; staff accept, edit or reject, and edits are audited by field (US-16); service limited to the business's list; dates outside the window dropped; contacts never extracted | Extraction eval set (`evals/extraction/`, US-13) | Mitigated: eval PASS 2026-12-16 (prompt v3, gpt-oss-20b); re-run on any prompt or model change |
| AI-02 | Customer text contains instructions that steer the model (prompt injection) | 1 | High | Medium | Message wrapped in tags it can't escape; prompt treats it as data and flags attempts; schema enum and our checks bound every field; AI can't write records or act | Injection eval cases (`*-inj-*` in `evals/extraction/cases.jsonl`) | Mitigated: eval PASS 2026-12-16 (prompt v3, gpt-oss-20b); re-run on any prompt or model change |
| AI-03 | Urgency misclassified, so an emergency waits in the queue | 1 | Medium | High | Urgency definitions in the prompt; any missed urgent case fails the eval; staff still read every enquiry | Urgent eval cases (`*-ug-*`), missed-urgent hard fail | Mitigated: eval PASS 2026-12-16 (prompt v3, gpt-oss-20b); re-run on any prompt or model change |
| AI-04 | Drafted reply gives clinical advice or promises a price or slot | 1 | TBD | TBD | TBD (staff approval, output checks) | Draft eval cases | Open |
| AI-05 | Personal data sent to the LLM provider beyond what the task needs | 1 | Medium | Medium | Synthetic data only; the call log stores no text (ADR-0007); prompt context limited to business, services, received time and message (US-15). Free tiers may train on prompts, so real data would need a paid no-training tier | `test_log_holds_no_message_text`, `test_prompt_never_contains_customer_name_or_contacts` | Open |
| AI-06 | Invalid or malformed model output reaches the database | 1 | Medium | Medium | `call_llm` parses with Pydantic; failures are logged as `invalid_output` and raised, nothing is returned | `test_failed_call_is_logged_and_raises` | Mitigated (gateway); US-15 adds business-rule checks |
| AI-07 | Answer from the knowledge base not supported by an approved source | 3 | TBD | TBD | TBD | RAG eval set | Open |
| AI-08 | Agent takes a consequential action without approval | 4 | TBD | TBD | TBD | Tool-permission tests | Open |
| AI-09 | Cost or latency of LLM calls grows unnoticed | 6 | TBD | TBD | TBD | Monitoring | Open |
| AI-10 | One tenant's data reaches another tenant's prompt, retrieval results, cache or agent tool call | 1, 3, 4 | TBD | High | Context built only from tenant-scoped services; business_id filter on every retrieval; tenant from request context, never model output (ADR-0006) | Cross-tenant eval and test cases | Open |

Related: [ADR-0004](adr/0004-llm-bounded-role.md) (the LLM only proposes), [ADR-0006](adr/0006-multi-tenancy.md) (tenant isolation), and the never-do list in `CLAUDE.md`.
