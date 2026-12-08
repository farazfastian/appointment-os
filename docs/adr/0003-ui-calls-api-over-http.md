# ADR-0003 Streamlit calls FastAPI over HTTP

Status: Accepted (2026-12-08)

## Context

The brief needs both a Streamlit UI and a FastAPI backend, and forbids the UI from touching the database. Streamlit could import service functions directly, which is simpler but makes the API optional and lets UI code drift towards the data layer.

## Decision

The Streamlit app talks to the backend only through `app/ui/api_client.py`, which calls the FastAPI routes with `httpx`. The UI imports nothing from `app.modules`, `app.shared`, `app.api` or SQLAlchemy; an `import-linter` contract enforces this.

## Consequences

The API is the single entry point, so validation, tenancy, audit and (in Phase 6) auth sit in one place, and any future UI or channel uses the same contract. Cost: two processes to run, and the UI must show a clear message when the backend is down.
