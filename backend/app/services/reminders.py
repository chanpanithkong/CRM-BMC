"""Task reminders: cancel, move and deliver (BR-ACT-01, BR-ACT-02, FR-058), and the external view of notes (FR-060)."""
import uuid
from datetime import timedelta
from typing import Iterable, Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.tenancy import set_tenant
from app.models.access import Tenant
from app.models.base import utc_now
from app.models.platform import Notification
from app.models.sales import Note, Reminder, Task


async def pending(db: AsyncSession, task_id: uuid.UUID) -> Sequence[Reminder]:
    stmt = select(Reminder).where(Reminder.task_id == task_id, Reminder.state == "PENDING").with_for_update().execution_options(populate_existing=True)
    return (await db.execute(stmt)).scalars().all()


async def cancel(db: AsyncSession, task_id: uuid.UUID) -> int:
    rows = await pending(db, task_id)
    for r in rows:
        r.state = "CANCELLED"
    return len(rows)


async def shift(db: AsyncSession, task_id: uuid.UUID, by: timedelta) -> int:
    """Move reminders that have not come due by the same interval as the task."""
    now = utc_now()
    rows = sorted((r for r in await pending(db, task_id) if r.fire_at > now), key=lambda r: r.fire_at, reverse=by > timedelta(0))
    sent = {(r.fire_at, r.recipient_id) for r in (await db.execute(select(Reminder).where(Reminder.task_id == task_id, Reminder.state == "SENT"))).scalars()}
    for r in rows:  # one at a time, furthest first, so no two ever hold the same time
        if (r.fire_at + by, r.recipient_id) in sent:
            r.state = "CANCELLED"  # that time was already announced to this person
        else:
            r.fire_at += by
        await db.flush()
    return len(rows)


async def dispatch(db: AsyncSession, limit: int = 200) -> int:
    """Send due reminders once each. Any number of workers may run this at the same time."""
    due = (
        select(Reminder.id, Reminder.recipient_id, Task.id.label("task_id"), Task.subject, Task.doc_no)
        .join(Task, Task.id == Reminder.task_id)
        .where(Reminder.state == "PENDING", Reminder.fire_at <= utc_now(), Task.status == "OPEN").order_by(Reminder.fire_at).limit(limit)
    )
    sent = 0
    for r in (await db.execute(due)).all():
        now = utc_now()
        claim = (
            update(Reminder).where(Reminder.id == r.id, Reminder.state == "PENDING", Reminder.fire_at <= now)
            .values(state="SENT", sent_at=now, updated_at=now, row_version=Reminder.row_version + 1)
        )
        if (await db.execute(claim, execution_options={"synchronize_session": False})).rowcount:
            db.add(Notification(user_id=r.recipient_id, title="Task reminder", message=f"{r.doc_no}: {r.subject}", href=f"/tasks?open={r.task_id}", topic=f"reminder:{r.id}"))
            sent += 1
        await db.commit()  # one short transaction per message
    return sent


async def dispatch_all() -> None:
    async with AsyncSessionLocal() as db:
        tenants = (await db.execute(select(Tenant.id).where(Tenant.active))).scalars().all()
    for tenant_id in tenants:
        async with AsyncSessionLocal() as db:
            await set_tenant(db, tenant_id)
            await dispatch(db)


async def external_notes(db: AsyncSession, contact_ids: Iterable[uuid.UUID]) -> Sequence[Note]:
    """The only way notes may enter offers, emails or exports for customers: internal ones never leave (FR-060)."""
    stmt = select(Note).where(Note.contact_id.in_(set(contact_ids)), Note.visibility == "EXTERNAL").order_by(Note.created_at)
    return (await db.execute(stmt)).scalars().all()
