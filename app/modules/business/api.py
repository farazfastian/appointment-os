from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Tenant, get_db, get_tenant

from . import service
from .schemas import BusinessRead, ServiceRead, StaffRead

router = APIRouter(prefix="/api/v1", tags=["business"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentTenant = Annotated[Tenant, Depends(get_tenant)]


@router.get("/businesses")
def list_businesses(db: DbSession) -> list[BusinessRead]:
    """The one tenant-free route: lists active businesses for the selector."""
    return service.list_active_businesses(db)


@router.get("/services")
def list_services(db: DbSession, _tenant: CurrentTenant) -> list[ServiceRead]:
    return service.list_services(db)


@router.get("/staff")
def list_staff(db: DbSession, _tenant: CurrentTenant) -> list[StaffRead]:
    return service.list_staff(db)
