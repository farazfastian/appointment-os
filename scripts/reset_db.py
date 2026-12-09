"""Drop every table, recreate them and load the sample data (ADR-0005: no migrations yet)."""

from app.api.deps import session_factory
from app.seed import seed_all
from app.shared.clock import SystemClock
from app.shared.db import Base

if __name__ == "__main__":
    factory = session_factory()
    engine = factory.kw["bind"]
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed_all(factory, SystemClock())
    print("Database reset and seeded.")
