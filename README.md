# Appointment OS

An AI-enabled appointment operations system for appointment-based service businesses, built as a learning project. It turns enquiries into confirmed appointments with staff in control and a full audit trail. Multi-tenant from day one, demonstrated with two synthetic businesses: a dental clinic and a hair salon.

**Synthetic data only.** Never enter real customer data.

Current milestone: Phase 0 and Slice 1 (enquiry capture and staff inbox, no AI yet). See [SPEC.md](SPEC.md) and [docs/delivery-roadmap.md](docs/delivery-roadmap.md).

## Run it locally

Needs Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env
uv run python scripts/reset_db.py
```

`reset_db.py` creates the tables and loads the sample data. Then start the API in one terminal:

```bash
uv run uvicorn app.main:app --reload
```

and the UI in a second terminal, in the same folder:

```bash
uv run streamlit run app/ui/Home.py
```

The API runs on http://127.0.0.1:8000 (interactive docs at `/docs`), the UI on http://localhost:8501.

- Public form for the dental clinic: `http://localhost:8501/Submit_Enquiry?business=bright-smile-dental`
- Public form for the salon: `http://localhost:8501/Submit_Enquiry?business=glow-hair-studio`
- Staff inbox: `http://localhost:8501/Staff_Inbox` (pick the business in the sidebar)
- Enquiry detail: click **Open** on an inbox row, or go to `http://localhost:8501/Enquiry_Detail`

Until Phase 6 adds login, the business and the staff member are chosen in the sidebar. This is a deliberate stand-in.

Until Phase 2 there are no migrations (ADR-0005): after pulling a change to the models, run `scripts/reset_db.py` again. This wipes local data.

## Demo

Follow the journeys in [docs/journeys.md](docs/journeys.md). J1 and J6 work end to end in the walking skeleton.

## Develop

```bash
uv run pre-commit install
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy app
uv run lint-imports
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for how work flows, and [CLAUDE.md](CLAUDE.md) for the rules AI assistants follow here.

## Docs

- [Architecture](docs/architecture.md) and [decisions (ADRs)](docs/adr/)
- [Glossary](docs/glossary.md)
- [User journeys](docs/journeys.md)
- [Value case](docs/value-case.md)
- [AI risk register](docs/ai-risk-register.md)
