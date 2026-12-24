"""Tamper-evident audit trail (BR-AUD-01, SEC-23)."""
import hashlib
import json
import uuid
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import client_ip, correlation_id
from app.core.crypto import mask_changes
from app.core.tenancy import current_tenant
from app.models.base import utc_now
from app.models.governance import AuditEvent, AuditHead

if TYPE_CHECKING:
    from app.core.deps import CurrentUser


def _digest(e: AuditEvent) -> str:
    body = {
        "seq": e.seq, "tenant": str(e.tenant_id), "branch": str(e.branch_id), "actor": str(e.actor_id), "role": e.role_code,
        "action": e.action, "object": e.object_ref, "correlation": e.correlation_id, "ip": e.ip_address, "reason": e.reason,
        "before": e.before, "after": e.after, "at": e.created_at.isoformat(),
    }
    return hashlib.sha256((e.prev_hash + json.dumps(body, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()


def system(db: AsyncSession, branch_id: Optional[uuid.UUID]) -> Any:
    """The actor of scheduled work: no person, named SYSTEM in the trail."""
    return outsider(db, branch_id, "SYSTEM")


def outsider(db: AsyncSession, branch_id: Optional[uuid.UUID], role: str) -> Any:
    """An actor without an account."""
    return SimpleNamespace(id=None, tenant_id=current_tenant(db), branch_id=branch_id, role=role)


async def record(
    db: AsyncSession,
    user: "CurrentUser",
    action: str,
    object_type: str,
    object_id: uuid.UUID,
    before: Optional[dict[str, Any]] = None,
    after: Optional[dict[str, Any]] = None,
    reason: Optional[str] = None,
) -> AuditEvent:
    """Append one event. Call last, just before commit: it holds the tenant's chain lock until then."""
    head = (
        await db.execute(
            update(AuditHead).values(seq=AuditHead.seq + 1).returning(AuditHead.id, AuditHead.seq, AuditHead.last_hash),
            execution_options={"synchronize_session": False},
        )
    ).one()
    event = AuditEvent(
        tenant_id=user.tenant_id, branch_id=user.branch_id, created_at=utc_now(), created_by=user.id, actor_id=user.id,
        role_code=user.role, action=action, object_ref=f"{object_type}:{object_id}", correlation_id=correlation_id(),
        ip_address=client_ip() or None, reason=reason, before=mask_changes(before), after=mask_changes(after),
        seq=head.seq, prev_hash=head.last_hash,
    )
    event.row_hash = _digest(event)
    db.add(event)
    await db.execute(
        update(AuditHead).where(AuditHead.id == head.id).values(last_hash=event.row_hash),
        execution_options={"synchronize_session": False},
    )
    await db.flush()
    return event


def is_intact(event: AuditEvent) -> bool:
    return _digest(event) == event.row_hash


async def verify_chain(db: AsyncSession) -> Optional[int]:
    """Return the sequence number of the first broken link, or None when the whole chain holds."""
    prev, expected = "0" * 64, 1
    result = await db.stream_scalars(select(AuditEvent).order_by(AuditEvent.seq).execution_options(yield_per=500))
    async for e in result:
        if e.seq != expected or e.prev_hash != prev or not is_intact(e):
            return expected
        prev, expected = e.row_hash, expected + 1
    head = (await db.execute(select(AuditHead))).scalar_one()
    return None if head.last_hash == prev and head.seq == expected - 1 else expected
