# ADR-0005 No migration tool until the booking phase

Status: Accepted (2026-12-08)

## Context

Until booking exists, the database holds only reseedable synthetic data, and the schema will change in every phase. Alembic adds files and a workflow to learn with nothing to protect yet.

## Decision

Phase 0 and Phase 1 build the schema with `Base.metadata.create_all()` (the API also does this on start) and rebuild it with `scripts/reset_db.py`. Alembic is introduced at the start of Phase 2 (booking), with a baseline migration taken from the schema at that point.

## Consequences

Any schema change before Phase 2 means resetting the local database, which loses manual test data; the README says so. From Phase 2, every schema change is a migration that is reviewed like code.
