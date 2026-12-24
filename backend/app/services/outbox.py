"""Reliable delivery to connectors: write events before commit, deliver after commit (SRS 12.4)."""
import uuid
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable, Optional

from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import current_tenant
from app.models.base import utc_now
from app.models.integration import OutboxEvent, Receipt

# A transport returns only when the provider acknowledged the event, and raises otherwise.
Transport = Callable[[OutboxEvent], Awaitable[None]]


def enqueue(db: AsyncSession, connector_id: uuid.UUID, event_key: str, payload_ref: str) -> OutboxEvent:
    """Call inside the business transaction, so the event exists only if the change commits."""
    row = OutboxEvent(connector_id=connector_id, event_key=event_key, payload_ref=payload_ref)
    db.add(row)
    return row


class DeliveryError(Exception):
    """Not acknowledged, with a short reason that is safe to show."""


async def dispatch(
    db: AsyncSession, transport: Transport, limit: int = 100, only: Any = None, on_failure: Optional[Transport] = None
) -> tuple[int, int]:
    """Try due events, saving after each one. An unacknowledged event stays pending with a longer wait (FR-130).

    A crash between delivery and saving repeats the event, so receivers must honour its key.
    """
    delivered = failed = 0
    for _ in range(limit):
        stmt = select(OutboxEvent).where(OutboxEvent.delivered_at.is_(None), OutboxEvent.next_attempt_at <= utc_now())
        if only is not None:
            stmt = stmt.where(only)
        stmt = stmt.order_by(OutboxEvent.created_at, OutboxEvent.id).limit(1).with_for_update(skip_locked=True).execution_options(populate_existing=True)
        event = (await db.execute(stmt)).scalar_one_or_none()
        if event is None:
            break
        event.attempts += 1
        try:
            await transport(event)
        except Exception as exc:  # noqa: BLE001  any failure means "not acknowledged"
            event.last_error = str(exc) if isinstance(exc, DeliveryError) else type(exc).__name__
            event.next_attempt_at = utc_now() + timedelta(minutes=min(2**event.attempts, 24 * 60))
            failed += 1
            if on_failure:
                await on_failure(event)
        else:
            event.delivered_at, event.last_error = utc_now(), None
            delivered += 1
        await db.commit()
    return delivered, failed


async def record_receipt(db: AsyncSession, connector_id: uuid.UUID, event_key: str, received: datetime) -> bool:
    """FR-132: returns False, and stores nothing, when this connector already reported the event."""
    dialect = db.get_bind().dialect.name
    insert = (postgresql if dialect == "postgresql" else sqlite).insert(Receipt)
    stmt = insert.values(
        id=uuid.uuid4(), tenant_id=current_tenant(db), connector_id=connector_id, event_key=event_key, received=received, created_at=utc_now()
    ).on_conflict_do_nothing(index_elements=["connector_id", "event_key"])
    return (await db.execute(stmt.returning(Receipt.id))).scalar_one_or_none() is not None
