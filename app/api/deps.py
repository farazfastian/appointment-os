"""Request dependencies: one database session (unit of work) per request, the tenant, the clock."""

from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.modules.business import get_active_business_by_slug
from app.shared.clock import Clock, SystemClock
from app.shared.db import make_engine, make_session_factory
from app.shared.errors import DomainError
from app.shared.llm import LLMClient, OpenAICompatibleClient
from app.shared.tenancy import set_tenant


class MissingTenantHeader(DomainError):
    status_code = 400
    code = "missing_tenant"


class UnknownTenant(DomainError):
    status_code = 404
    code = "unknown_tenant"


@dataclass(frozen=True)
class Tenant:
    id: int
    slug: str
    timezone: str


@lru_cache
def session_factory() -> sessionmaker[Session]:
    return make_session_factory(make_engine(get_settings().database_url))


def get_db() -> Iterator[Session]:
    """One session per request. Routes that write call commit(); anything else rolls back."""
    session = session_factory()()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def get_tenant(
    db: Annotated[Session, Depends(get_db)],
    x_tenant: Annotated[str | None, Header()] = None,
) -> Tenant:
    """Stand-in until Phase 6: the tenant comes from the X-Tenant header (a business slug)."""
    if not x_tenant:
        raise MissingTenantHeader("Send the X-Tenant header with the business slug.")
    business = get_active_business_by_slug(db, x_tenant)
    if business is None:
        raise UnknownTenant(f"No active business '{x_tenant}'.")
    set_tenant(db, business.id)
    return Tenant(id=business.id, slug=business.slug, timezone=business.timezone)


def get_clock() -> Clock:
    return SystemClock()


class AINotConfigured(DomainError):
    status_code = 503
    code = "ai_not_configured"


@lru_cache
def _llm_client(
    base_url: str, api_key: str, model: str, reasoning_effort: str | None
) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        base_url=base_url, api_key=api_key, model=model, reasoning_effort=reasoning_effort
    )


def get_llm_client(settings: Annotated[Settings, Depends(get_settings)]) -> LLMClient:
    """The configured LLM provider (ADR-0007). Tests override this with a fake client."""
    if not settings.llm_api_key:
        raise AINotConfigured("AI suggestions are off: set LLM_API_KEY in .env (see .env.example).")
    return _llm_client(
        settings.llm_base_url,
        settings.llm_api_key,
        settings.llm_model,
        settings.llm_reasoning_effort,
    )
