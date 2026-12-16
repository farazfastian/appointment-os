from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import Tenant, get_clock, get_db, get_tenant
from app.shared.clock import Clock

from . import service
from .schemas import FreeSlot, TimeOfDayFilter

router = APIRouter(prefix="/api/v1/booking", tags=["booking"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentTenant = Annotated[Tenant, Depends(get_tenant)]
CurrentClock = Annotated[Clock, Depends(get_clock)]


@router.get("/free-slots")
def free_slots(
    db: DbSession,
    _tenant: CurrentTenant,
    clock: CurrentClock,
    service_id: int,
    date: Annotated[date, Query()],
    time_of_day: TimeOfDayFilter | None = None,
) -> list[FreeSlot]:
    """Free start times for a service on a local date, optionally within a time of day."""
    return service.find_free_slots(
        db, service_id=service_id, on=date, time_of_day=time_of_day, clock=clock
    )
