"""Frequent background work: reminders, campaigns, support deadlines and messages. Safe to run in several processes."""
import uuid

from sqlalchemy import func, select

from app.core import metrics
from app.core.database import AsyncSessionLocal
from app.core.tenancy import set_tenant
from app.models.access import Tenant
from app.models.campaigns import Recipient
from app.models.integration import OutboxEvent
from app.models.platform import JobFailure
from app.models.support import CaseMessage
from app.services import campaigns, connectors, jobs, reminders, support

JOBS = {"reminders": reminders.dispatch, "campaigns": campaigns.work, "support": support.work, "connectors": connectors.work}


async def run_frequent_jobs() -> None:
    async with AsyncSessionLocal() as db:
        tenants = (await db.execute(select(Tenant.id).where(Tenant.active))).scalars().all()
    reached = [t for t in tenants if await jobs.reachable(t)]
    metrics.DEDICATED_DOWN.set(len(tenants) - len(reached))
    for tenant_id in reached:
        async with AsyncSessionLocal() as db:
            await set_tenant(db, tenant_id)
            failing, not_due = await jobs.waiting(db)
        for name, job in JOBS.items():
            if name in not_due:
                continue
            async with AsyncSessionLocal() as db:
                await set_tenant(db, tenant_id)
                try:
                    await job(db)
                except Exception as exc:  # noqa: BLE001  one failing job must not stop the others
                    await db.rollback()
                    await jobs.failed(tenant_id, name, exc)
                    continue
            if name in failing:
                await jobs.recovered(tenant_id, name)
    await measure_queues(reached)


async def measure_queues(tenants: list[uuid.UUID]) -> None:
    """Row-level security shows one workspace at a time, so the depths are added up here."""
    depth = dict.fromkeys(("outbox", "campaign_messages", "case_messages", "failing_jobs"), 0)
    counts = {
        "outbox": select(func.count(OutboxEvent.id)).where(OutboxEvent.delivered_at.is_(None)),
        "campaign_messages": select(func.count(Recipient.id)).where(Recipient.delivery_state == "PENDING"),
        "case_messages": select(func.count(CaseMessage.id)).where(CaseMessage.delivery_state == "PENDING"),
        "failing_jobs": select(func.count(JobFailure.id)),
    }
    for tenant_id in tenants:
        async with AsyncSessionLocal() as db:
            await set_tenant(db, tenant_id)
            for name, stmt in counts.items():
                depth[name] += (await db.execute(stmt)).scalar_one()
    for name, n in depth.items():
        metrics.QUEUE.labels(name).set(n)
