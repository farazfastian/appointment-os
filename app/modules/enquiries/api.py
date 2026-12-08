from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import Tenant, get_clock, get_db, get_tenant
from app.modules.governance import Actor
from app.shared.clock import Clock

from . import service
from .models import EnquiryChannel, EnquiryStatus
from .schemas import EnquiryCreate, EnquiryRead

router = APIRouter(prefix="/api/v1/enquiries", tags=["enquiries"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentTenant = Annotated[Tenant, Depends(get_tenant)]
CurrentClock = Annotated[Clock, Depends(get_clock)]


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_enquiry(
    data: EnquiryCreate, db: DbSession, _tenant: CurrentTenant, clock: CurrentClock
) -> EnquiryRead:
    """Public form submission: always channel web_form, actor customer."""
    created = service.create_enquiry(
        db, data, channel=EnquiryChannel.WEB_FORM, actor=Actor.customer(), clock=clock
    )
    db.commit()
    return created


@router.get("")
def list_enquiries(
    db: DbSession,
    _tenant: CurrentTenant,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[EnquiryRead]:
    return service.list_enquiries(db, limit=limit, offset=offset)


@router.get("/status-counts")
def status_counts(db: DbSession, _tenant: CurrentTenant) -> dict[EnquiryStatus, int]:
    return service.status_counts(db)
