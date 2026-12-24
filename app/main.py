"""FastAPI application: wires module routers, error handling and the health check."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_db, session_factory
from app.api.errors import install_error_handlers
from app.modules.booking.api import router as booking_router
from app.modules.business.api import router as business_router
from app.modules.enquiries.api import router as enquiries_router
from app.shared.db import Base


@asynccontextmanager
async def _create_tables(_app: FastAPI) -> AsyncIterator[None]:
    # ADR-0005: no migration tool until Phase 2; create missing tables on start.
    Base.metadata.create_all(session_factory().kw["bind"])
    yield


def create_app(*, create_tables: bool = False) -> FastAPI:
    app = FastAPI(
        title="Appointment OS",
        version="0.1.0",
        lifespan=_create_tables if create_tables else None,
    )
    install_error_handlers(app)
    app.include_router(business_router)
    app.include_router(enquiries_router)
    app.include_router(booking_router)

    @app.get("/health", tags=["health"])
    def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "db": "ok"}

    return app


app = create_app(create_tables=True)
