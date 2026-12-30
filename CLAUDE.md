# Working rules for AI assistants on this repo

Read the feature's intent in `intent/`, `SPEC.md` (the index) and the module spec in `docs/spec/`, its Build Plan in `build-plans/`, this file and the relevant code before changing anything. Architecture: `docs/architecture.md`. Decisions: `docs/adr/`.

## Workflow (every feature)

The flow is **Intent → Spec → Build Plan → Build and test**. This file holds the standing rules every step follows.

1. **Intent.** A new feature or phase starts with `intent/<feature>.md` (what and why, no how). The owner corrects and accepts it. See `intent/README.md`.
2. **Spec.** Derive the module spec in `docs/spec/<module>.md` (rules and Given/When/Then stories), the SPEC.md index and any ADRs from the accepted intent. Every module spec has a `## Diagrams` section with a Mermaid sequence diagram of its main flow and an ER diagram of its tables; keep them in step with the code.
3. **Build Plan.** For each story, write `build-plans/US-NN.md` (see `build-plans/README.md`) and wait for the owner's approval. Implement only the approved scope.
4. Build test-first: turn the story's Given/When/Then into failing tests, run them and see them fail, write the least code that passes, then refactor with tests green.
5. Never edit a committed test to make code pass. If a test is wrong, fix it in its own commit and say why. A hook in `.claude/settings.json` blocks Claude's file tools from editing committed files under `tests/`.
6. Run all checks (below); fix failures.
7. Update the module spec in `docs/spec/` (and the SPEC.md index), ADRs and `docs/` in the same PR as the code.
8. Open a PR using the template, with a summary of changed files and check results. The owner reviews and merges.

LLM features (Phase 1 onward) are eval-first: labelled cases and a pass threshold before the prompt. Code around the LLM is tested against a fake client.

## Commands

| Task | Command |
| --- | --- |
| Install | `uv sync` |
| Reset and seed the database | `uv run python scripts/reset_db.py` |
| Run the API | `uv run uvicorn app.main:app --reload` |
| Run the UI | `uv run streamlit run app/ui/Home.py` |
| All tests | `uv run pytest` |
| One test file | `uv run pytest tests/test_tenancy.py` |
| Lint / format | `uv run ruff check .` / `uv run ruff format .` |
| Types | `uv run mypy app evals` |
| Extraction eval | `uv run python -m evals.run_extraction` |
| Slot-proposal eval | `uv run python -m evals.run_slot_proposal --proposer stub` (real model: `--proposer llm --delay 20`; re-run a few cases with `--only id1,id2`) |
| Import boundaries | `uv run lint-imports` |
| Git hooks | `uv run pre-commit install` |

If a command fails, diagnose it and propose a fix before continuing.

## Architecture rules

- Modular monolith (ADR-0001). Modules live in `app/modules/<name>/` with `api.py`, `service.py`, `repository.py`, `models.py`, `schemas.py`.
- A module's public interface is its `__init__.py`. Other modules use only that; never another module's repository or models. Dependencies point one way: `enquiries -> booking -> customers | business -> governance`. `import-linter` enforces this.
- Each module owns its tables. No cross-module joins in repositories.
- `app/shared/` imports no module. The UI talks to the backend only through `app/ui/api_client.py` over HTTP (ADR-0003).
- One unit of work per request. Services flush, never commit; write routes commit once at the end.
- Services return Pydantic schemas, not ORM objects.
- Use the injectable `Clock`, never `datetime.now()` in business logic.
- API errors use one format: `{"error": code, "message": text, "fields"?: {...}}`. Raise `DomainError` subclasses from services.

## Multi-tenancy (ADR-0006)

- Every new model except `Business` inherits `TenantScoped`. A test fails otherwise.
- Never filter by `business_id` by hand in repositories; the session hooks do it.
- Foreign keys between tenant-owned tables are composite with `business_id`.
- No raw SQL outside migrations and tests.
- Any new tenant-facing route depends on `get_tenant`.
- Add isolation tests for every new table or query that could leak across tenants.

## Never

- Commit secrets or `.env` files. Use `.env.example` placeholders.
- Use real patient, customer, medical, financial or business data.
- Let the LLM write business records directly or take consequential actions without staff approval (ADR-0004).
- Send any external message without approval. No WhatsApp, payments or cloud deployment until the roadmap says so.
- Add dependencies, or features outside the approved scope, without approval.
- Log names, contact details or message text.

## Conventions

- Python 3.12, type hints everywhere, `mypy --strict` clean.
- Branches: `feat/US-07-status-change`, `fix/...`, `docs/...`. Conventional Commit messages (`feat:`, `fix:`, `test:`, `docs:`, `chore:`). Squash-merge.
- Prefer simple, explicit code over clever abstractions.
