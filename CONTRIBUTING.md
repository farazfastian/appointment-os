# Contributing

## How work flows

1. **Story.** Each piece of work is a GitHub Issue written as a user story with Given/When/Then acceptance criteria (see SPEC.md and `docs/spec/`).
2. **Plan.** The plan is approved before any code is written.
3. **Branch.** `feat/US-07-status-change` (or `fix/`, `docs/`, `chore/`), short-lived, from `main`.
4. **Test-first.** Failing tests from the acceptance criteria, then code, then refactor.
5. **PR.** Fill in the template, link the issue (`Closes #N`), paste the check results. CI must be green.
6. **Review and merge.** The owner reviews, tries it, and squash-merges.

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
