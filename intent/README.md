# Intent

The first stage of the AI-native flow: **Intent → Spec → Build Plan → Build and test**.

An intent file says *what* is wanted and *why*, in plain language, before any spec or code. One file per feature or phase: `intent/<feature-slug>.md`. Keep it under a page, with no implementation detail.

```
# <Feature name>
Author: <name> · Status: draft | accepted | rejected · Date: <YYYY-MM-DD>

## Problem
## Proposed outcome
## Affected users and systems
## Constraints
## Out of scope
## Open questions
```

The owner corrects the draft and it is merged with `Status: accepted`. The module spec (`docs/spec/<module>.md`, with Given/When/Then stories) and any ADRs are then derived from it. Later changes to the intent go through git, not chat.
