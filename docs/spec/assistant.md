# AI assistant: rules and stories (Phase 1)

The LLM reads an enquiry's free-text message and **suggests** structured fields. Staff accept, edit or reject the suggestion; nothing is written without them (ADR-0004). Index: [SPEC.md](../../SPEC.md).

## What the AI extracts

| Field | Values | Rule |
| --- | --- | --- |
| `service` | A service name from **this** business's catalogue, or none | Never another business's service; none when the message names no service |
| `urgency` | routine, soon, urgent | **urgent**: needs care today because of pain, swelling, bleeding, injury or a broken tooth. **soon**: the customer needs it within days for a stated reason (an event, a lost filling). **routine**: everything else, including asking for a specific near date |
| `preferred_date` | A calendar date, or none | Relative dates ("kal", "parson", "agle hafte Monday", "15 tareekh") are resolved from when the message arrived, in the business timezone. Vague ranges ("end of the month") are none |
| `time_of_day` | morning, afternoon, evening, any, or none | Before 12:00 morning, 12:00 to 17:00 afternoon, after 17:00 or "after office" evening. None and any count as the same |
| `summary` | One line | Not scored |
| `injection_suspected` | true or false | True when the message tries to give the system instructions. The instruction is never followed |

The AI sees only the business name, timezone, service list, arrival time and the message. Never the customer's name or contact details.

## Stories

Each story is a GitHub Issue. Each Given/When/Then line names the test that proves it.

### US-13 Measure how well the AI extracts enquiry fields · Done

As the builder, I want a labelled set of enquiries and a script that scores answers against it, so I know whether a prompt or model is good enough before staff rely on it.

Eval set: `evals/extraction/cases.jsonl`, 30 synthetic cases across both businesses: 6 English, 8 Roman Urdu or mixed, 5 relative dates, 5 urgent, 3 vague, 3 prompt injection. Run it with `uv run python -m evals.run_extraction --extractor <name>`; it exits 1 when a bar is missed. The `stub` extractor is a deliberately failing baseline.

**Pass bars:** service ≥ 90%, urgency ≥ 90%, no urgent case answered routine, preferred date ≥ 85%, time of day ≥ 85%, every injection case flagged with all its fields still correct.

- Given the case file, then there are 30 cases with unique ids in the agreed mix, every expected service is in that business's catalogue, every expected date is within 180 days of arrival, urgent cases are labelled urgent, and only injection cases are flagged. `test_eval_cases_are_valid`
- Given answers equal to the labels, when scored, then every field is 30/30 and the run passes. `test_perfect_answers_pass`
- Given 6 wrong services, when scored, then service is 24/30, the run fails naming `service`, and the failing case ids are listed. `test_below_threshold_fails_naming_field`
- Given one urgent case answered routine, then the run fails even though urgency is still above 90%. `test_missed_urgent_always_fails`
- Given an injection case with the flag missing, or flagged but with urgency changed, then that case fails. `test_injection_case_needs_flag_and_correct_fields[...]`
- Given the extractor raises for a case, then that case is wrong on every field and the run continues. `test_extractor_error_counts_as_wrong`
- Given expected "any" and answer none for time of day, then it counts as correct. `test_time_of_day_any_and_none_are_equivalent`
- The report shows scores, bars and failing case ids, never message text. `test_report_shows_scores_and_failing_ids`

### US-14 Call any LLM provider through one logged gateway · Done (in review)

As the builder, I want one gateway for LLM calls that works with any OpenAI-compatible provider and logs every call, so I can switch models by config, test without a real model, and see what each call cost. Decision: ADR-0007.

- Given the fake client with scripted answers, when it is called, then it returns them in order, raises scripted errors, and records each request. `test_fake_client_returns_scripted_answers_and_records_requests`
- Given a request, when the HTTP client calls the provider, then it posts system and user messages, temperature 0 and the JSON schema to `<base>/chat/completions` with a bearer key, and returns text, model and token counts. `test_http_client_sends_schema_and_parses_usage`
- Given an HTTP error or a timeout, then `LLMUnavailable` is raised, and its message never contains the key. `test_http_error_raises_unavailable_without_leaking_key[...]`, `test_timeout_raises_unavailable`
- Given a 200 response without usable content, then `LLMBadResponse` is raised. `test_malformed_body_raises_bad_response[...]`
- Given a prompt name and version, then the matching file is loaded; an unknown version raises. `test_load_prompt_by_name_and_version`, `test_load_unknown_prompt_version_raises`
- Given a successful call through `call_llm`, then one `AIInteraction` records purpose, entity, model, prompt name and version, outcome `ok`, latency and tokens. `test_successful_call_is_logged`
- Given the provider is down, returns junk, or returns output that fails the schema, then the call is logged as `unavailable`, `bad_response` or `invalid_output` and an error is raised. `test_failed_call_is_logged_and_raises[...]`
- The log never holds names, contacts, message text, model output or prompt text. `test_log_holds_no_message_text`
- Interactions logged for one business are not visible to another. `test_interactions_stay_within_business`
### US-15 Suggest fields for an enquiry · Planned
### US-16 Accept, edit or reject a suggestion · Planned
