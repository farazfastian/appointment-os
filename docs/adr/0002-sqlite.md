# ADR-0002 Use SQLite as the system of record for now

Status: Accepted (2026-12-08)

## Context

Everything runs locally with synthetic data and one user at a time. No server database is needed to learn the domain.

## Decision

SQLite through SQLAlchemy 2.x, file at `data/appointment_os.db` (git-ignored). Tests use in-memory SQLite. Foreign keys are switched on for every connection (`PRAGMA foreign_keys=ON`). Code uses SQLAlchemy constructs only, no SQLite-specific SQL. Money is stored as whole rupees in an integer column. Datetimes are stored as UTC and always returned timezone-aware.

## Consequences

Zero setup and an easy reset. SQLite allows one writer at a time, so double-booking prevention in Phase 2 must rely on a transaction plus a uniqueness check, not row locks. Moving to PostgreSQL is expected before any real deployment (Phase 6); keeping to portable SQLAlchemy keeps that move small.
