# ADR-0001 Build a modular monolith

Status: Accepted (2026-12-08)

## Context

One developer, a local runtime, a learning goal, and a domain whose boundaries (enquiries, scheduling, knowledge, follow-ups) are still being discovered. Microservices would add network calls, deployment work and data-consistency problems before there is any load or team that needs them.

## Decision

One deployable Python application. Code is split into business-capability modules under `app/modules/`, each with `api.py`, `service.py`, `repository.py`, `models.py` and `schemas.py`. A module's public interface is what its `__init__.py` exports; everything else is private. Another module uses it only through that interface, never its repository or models. Shared infrastructure lives in `app/shared/` and imports no module.

Dependencies between modules point one way:

```
enquiries  ->  customers | business  ->  governance
```

A new dependency arrow needs a new ADR. The rules are enforced by `import-linter` contracts in `pyproject.toml`, run in pre-commit and CI.

## Consequences

One process to run, one database, simple transactions across modules: each API request is one unit of work, and services flush but never commit. Boundaries are enforced by tooling, not by the network. If a module ever needs to scale or deploy on its own, its public interface is the seam to cut along.
