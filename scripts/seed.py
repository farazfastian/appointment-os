"""Load the synthetic sample data into the configured database. Safe to run twice."""

from app.api.deps import session_factory
from app.seed import seed_all
from app.shared.clock import SystemClock
from app.shared.db import Base

if __name__ == "__main__":
    factory = session_factory()
    Base.metadata.create_all(factory.kw["bind"])
    seed_all(factory, SystemClock())
    print("Seeded sample data.")
