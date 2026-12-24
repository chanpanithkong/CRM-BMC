"""Tenant isolation, enforced in two layers.

1. ORM: every SELECT/UPDATE/DELETE on a tenant-owned entity gets `tenant_id = :current` added, and
   every new row is stamped with the current tenant. Without a tenant in context the query fails.
2. PostgreSQL row-level security (see alembic 0001): the same tenant id is published to the
   transaction as `app.tenant_id`, so a query that bypasses the ORM is still filtered.
"""
import uuid
from typing import Optional

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria

from app.core.context import SYSTEM, request_context

KEY = "tenant_id"


class TenantContextError(RuntimeError):
    pass


class TenantCrossingError(TenantContextError):
    """Code tried to write a row of another workspace."""


class LedgerImmutableError(RuntimeError):
    """Raised when code tries to change or delete an append-only row."""


async def set_tenant(db: AsyncSession, tenant_id: Optional[uuid.UUID]) -> None:
    db.info[KEY] = tenant_id
    if tenant_id is not None and (ctx := request_context.get()) is not SYSTEM:
        ctx.facts[KEY] = str(tenant_id)
    if tenant_id is not None and db.in_transaction() and db.get_bind().dialect.name == "postgresql":
        await db.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)})


def current_tenant(db: AsyncSession) -> uuid.UUID:
    tid = db.info.get(KEY)
    if tid is None:
        raise TenantContextError("No tenant in context")
    return tid


def install(session_cls: type[Session]) -> None:
    from app.models.base import LedgerMixin, TenantMixin

    @event.listens_for(session_cls, "after_begin")
    def _publish_tenant(session, transaction, connection):
        tid = session.info.get(KEY)
        if tid is not None and connection.dialect.name == "postgresql":
            connection.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tid)})

    @event.listens_for(session_cls, "do_orm_execute")
    def _filter_tenant(state: ORMExecuteState):
        mappers = state.all_mappers
        if state.is_update or state.is_delete:
            for m in mappers:
                if issubclass(m.class_, LedgerMixin):
                    raise LedgerImmutableError(f"{m.class_.__tablename__} is append-only")  # type: ignore[attr-defined]
        elif not state.is_select:
            return
        if state.is_column_load or state.is_relationship_load:
            return
        tid = state.session.info.get(KEY)
        if tid is None:
            if any(issubclass(m.class_, TenantMixin) for m in mappers):
                raise TenantContextError("Tenant-owned data queried without a tenant in context")
            return
        state.statement = state.statement.options(
            with_loader_criteria(TenantMixin, lambda cls: cls.tenant_id == tid, include_aliases=True)
        )

    @event.listens_for(session_cls, "before_flush")
    def _stamp_tenant(session, flush_context, instances):
        tid = session.info.get(KEY)
        for obj in session.new:
            if isinstance(obj, TenantMixin):
                if tid is None:
                    raise TenantContextError("Tenant-owned row written without a tenant in context")
                if obj.tenant_id is None:
                    obj.tenant_id = tid
                elif obj.tenant_id != tid:
                    raise TenantCrossingError("Row belongs to another tenant")
            if getattr(obj, "created_by", False) is None:
                obj.created_by = session.info.get("user_id")
        for obj in session.dirty:
            if not session.is_modified(obj):
                continue
            if isinstance(obj, LedgerMixin):
                raise LedgerImmutableError(f"{obj.__tablename__} is append-only")
            if hasattr(obj, "updated_by"):
                obj.updated_by = session.info.get("user_id")
        for obj in session.deleted:
            if isinstance(obj, LedgerMixin):
                raise LedgerImmutableError(f"{obj.__tablename__} is append-only")
