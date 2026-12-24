# Build Plans

The third stage of the AI-native flow: **Intent → Spec → Build Plan → Build and test**.

One Build Plan per story: `build-plans/US-NN.md`. It is written from the story in `docs/spec/<module>.md`, and the owner approves it before any code. It is merged in the story's PR, so the plan and the code stay together.

```
# US-NN <title>
Story: docs/spec/<module>.md · Issue: #N · Status: draft | approved · Date: <YYYY-MM-DD>

## Acceptance criteria → tests
<!-- Each Given/When/Then, and the test name that proves it. -->
## Changes by file
<!-- Files to add or change, and what each change does. -->
## Data and tenancy
<!-- New tables or columns, migrations, isolation tests. -->
## Diagrams
<!-- Which sequence or ER diagram in the module spec this story adds or updates. -->
## Out of scope
## Risks and open questions
```
