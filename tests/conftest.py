"""Shared fixtures: a fresh in-memory database per test, seeded with both sample businesses."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_clock, get_db
from app.main import create_app
from app.seed import seed_all
from app.shared.clock import FixedClock
from app.shared.db import Base, make_engine, make_session_factory
from app.shared.tenancy import set_tenant

DENTAL = "bright-smile-dental"
SALON = "glow-hair-studio"
NOW = datetime(2026, 12, 8, 7, 0, tzinfo=UTC)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(NOW)


@pytest.fixture
def session_factory(clock: FixedClock) -> Iterator[sessionmaker[Session]]:
    engine = make_engine("sqlite://", in_memory=True)
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    seed_all(factory, clock)
    yield factory
    engine.dispose()


def business_id(factory: sessionmaker[Session], slug: str) -> int:
    from app.modules.business import get_active_business_by_slug

    with factory() as session:
        business = get_active_business_by_slug(session, slug)
        assert business is not None
        return business.id


@pytest.fixture
def dental_id(session_factory: sessionmaker[Session]) -> int:
    return business_id(session_factory, DENTAL)


@pytest.fixture
def salon_id(session_factory: sessionmaker[Session]) -> int:
    return business_id(session_factory, SALON)


@pytest.fixture
def dental_session(session_factory: sessionmaker[Session], dental_id: int) -> Iterator[Session]:
    with session_factory() as session:
        set_tenant(session, dental_id)
        yield session


@pytest.fixture
def client(session_factory: sessionmaker[Session], clock: FixedClock) -> Iterator[TestClient]:
    app = create_app()

    def override_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_clock] = lambda: clock
    with TestClient(app) as test_client:
        yield test_client


def tenant(slug: str) -> dict[str, str]:
    return {"X-Tenant": slug}
