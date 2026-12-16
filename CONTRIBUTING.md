# Contributing

## How work flows

Intent → Spec → Build Plan → Build and test.

1. **Intent.** A new feature or phase starts as `intent/<feature>.md`: the problem, the outcome wanted and the constraints, in plain language. The owner accepts it.
2. **Spec.** The module spec in `docs/spec/<module>.md` gets the rules and user stories with Given/When/Then acceptance criteria; ADRs record decisions. Each module spec carries a Mermaid sequence diagram of its main flow and an ER diagram of its tables.
3. **Story.** Each story is a GitHub Issue with its Given/When/Then criteria.
4. **Build Plan.** `build-plans/US-NN.md` is approved before any code is written.
5. **Branch.** `feat/US-07-status-change` (or `fix/`, `docs/`, `chore/`), short-lived, from `main`.
6. **Test-first.** Failing tests from the acceptance criteria, then code, then refactor. Committed tests are not edited to make code pass (a Claude Code hook enforces this for AI edits).
7. **PR.** Fill in the template, link the issue (`Closes #N`), paste the check results. CI must be green.
8. **Review and merge.** The owner reviews, tries it, and squash-merges.

## Definition of Ready

- The story has Given/When/Then criteria and each names a test.
- Scope, dependencies and any new tables are clear.
- Tenant isolation is considered.

## Definition of Done

- Approved scope implemented, nothing more.
- Tests written first and passing; ruff, mypy and import-linter clean.
- The behaviour can be demonstrated (a journey step works).
- The module spec (`docs/spec/`), ADRs and docs updated in the same PR.
- Security, tenancy and audit considered.
- Merged to `main`.
