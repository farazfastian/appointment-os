"""Tenant isolation, enforced in one place (ADR-0006).

Every model except Business inherits TenantScoped. A session carries the current tenant;
hooks on every Session then:
- add `business_id = <tenant>` to every ORM select, update and delete on tenant-scoped models,
- stamp `business_id` on new rows and reject rows that belong to another tenant,
- raise MissingTenant when tenant data is touched on a session with no tenant.
Repositories never filter by tenant by hand.
"""

from typing import Any

from sqlalchemy import ForeignKey, event
from sqlalchemy.orm import (
    Mapped,
    ORMExecuteState,
    Session,
    declared_attr,
    mapped_column,
    with_loader_criteria,
)

_TENANT_KEY = "tenant_business_id"


class MissingTenant(RuntimeError):
    """Tenant data was touched on a session that has no current tenant."""


class CrossTenantWrite(RuntimeError):
    """A row from another tenant was added or moved in this session."""


class TenantScoped:
    @declared_attr
    def business_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("business.id"), nullable=False, index=True)


def set_tenant(session: Session, business_id: int) -> None:
    session.info[_TENANT_KEY] = business_id


def current_tenant(session: Session) -> int | None:
    value = session.info.get(_TENANT_KEY)
    return int(value) if value is not None else None


def _touches_tenant_data(state: ORMExecuteState) -> bool:
    return any(issubclass(m.class_, TenantScoped) for m in state.all_mappers)


@event.listens_for(Session, "do_orm_execute")
def _scope_statement(state: ORMExecuteState) -> None:
    if not (state.is_select or state.is_update or state.is_delete):
        return
    tenant = current_tenant(state.session)
    if tenant is None:
        if _touches_tenant_data(state):
            raise MissingTenant("set the tenant on the session before touching tenant data")
        return
    state.statement = state.statement.options(
        with_loader_criteria(
            TenantScoped,
            lambda cls: cls.business_id == tenant,
            include_aliases=True,
        )
    )


@event.listens_for(Session, "before_flush")
def _guard_writes(session: Session, _context: Any, _instances: Any) -> None:
    tenant = current_tenant(session)
    for obj in list(session.new) + list(session.dirty):
        if not isinstance(obj, TenantScoped):
            continue
        if tenant is None:
            raise MissingTenant("set the tenant on the session before writing tenant data")
        if obj.business_id is None:
            obj.business_id = tenant
        elif obj.business_id != tenant:
            raise CrossTenantWrite(
                f"{type(obj).__name__} belongs to business {obj.business_id}, session is {tenant}"
            )
