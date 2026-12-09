"""Business catalogue: tenants, their services and their staff."""

from sqlalchemy.orm import Session

from app.shared.tenancy import MissingTenant, current_tenant

from . import repository
from .schemas import BusinessRead, ServiceRead, StaffRead


def list_active_businesses(session: Session) -> list[BusinessRead]:
    return [BusinessRead.model_validate(b) for b in repository.active_businesses(session)]


def get_active_business_by_slug(session: Session, slug: str) -> BusinessRead | None:
    business = repository.business_by_slug(session, slug)
    if business is None or not business.is_active:
        return None
    return BusinessRead.model_validate(business)


def current_business(session: Session) -> BusinessRead:
    """The business this session is scoped to."""
    business_id = current_tenant(session)
    business = repository.business_by_id(session, business_id) if business_id else None
    if business is None:
        raise MissingTenant("No business is set for this session.")
    return BusinessRead.model_validate(business)


def list_services(session: Session) -> list[ServiceRead]:
    return [ServiceRead.model_validate(s) for s in repository.active_services(session)]


def get_service(session: Session, service_id: int) -> ServiceRead | None:
    service = repository.service_by_id(session, service_id)
    return ServiceRead.model_validate(service) if service else None


def get_active_service(session: Session, service_id: int) -> ServiceRead | None:
    """A service customers can ask for; None if unknown, inactive or another business's."""
    service = repository.service_by_id(session, service_id)
    return ServiceRead.model_validate(service) if service and service.is_active else None


def list_staff(session: Session) -> list[StaffRead]:
    return [StaffRead.model_validate(s) for s in repository.active_staff(session)]
