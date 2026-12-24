"""Daily jobs, once per tenant and local day: retention, audit chain verification, expired technical rows."""
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.core import rbac
from app.core.database import AsyncSessionLocal
from app.core.tenancy import set_tenant
from app.models.access import RefreshToken, Tenant
from app.models.base import utc_now
from app.models.platform import BackgroundJobRun, IdempotencyKey
from app.models.accounts import Hold
from app.services import audit, jobs, quotes, renewals, reports, retention, support_access
from app.services.notify import notify_role
from app.services.numbering import local_today

BULK = {"synchronize_session": False}


async def _retention(db: AsyncSession) -> str:
    removed = await retention.apply(db)
    await db.execute(delete(IdempotencyKey).where(IdempotencyKey.created_at < utc_now() - timedelta(hours=24)), execution_options=BULK)
    await db.execute(delete(RefreshToken).where(RefreshToken.expires_at < utc_now() - timedelta(days=1)), execution_options=BULK)
    return ", ".join(f"{k}: {v} removed" for k, v in removed.items()) or "no rules"


async def _verify(db: AsyncSession) -> str:
    broken = await audit.verify_chain(db)
    if broken is None:
        return "intact"
    for role in (rbac.ADMIN, rbac.AUDITOR):
        await notify_role(db, role, "Audit trail verification failed", f"First broken event: {broken}", "/audit-events", "audit-chain", "CRITICAL")
    return f"broken at event {broken}"


async def _expire_quotes(db: AsyncSession) -> str:
    return f"{await quotes.expire(db)} expired"


async def _review_holds(db: AsyncSession) -> str:
    due = (await db.execute(select(func.count(Hold.id)).where(Hold.released_at.is_(None), Hold.review_on <= local_today()))).scalar_one()
    if due:
        await notify_role(db, rbac.STEWARD, "Legal holds to review", str(due), "/holds?filter=state:ACTIVE", topic="holds-due")
    return f"{due} due"


async def _renewals(db: AsyncSession) -> str:
    made, expired = await renewals.daily(db)
    return f"{made} deals created, {expired} agreements expired"


async def _milestones(db: AsyncSession) -> str:
    return f"{await renewals.announce_milestones(db)} announced"


async def _support_access(db: AsyncSession) -> str:
    return f"{await support_access.end_expired(db)} ended"


async def _reports(db: AsyncSession) -> str:
    sent, withheld = await reports.deliver(db)
    return f"{sent} sent, {withheld} withheld"


JOBS = {
    "quote_expiry": _expire_quotes, "hold_review": _review_holds, "renewals": _renewals, "milestones": _milestones, "report_delivery": _reports, "support_access": _support_access,
    "retention": _retention, "audit_verification": _verify,
}


async def run_daily_jobs() -> None:
    async with AsyncSessionLocal() as db:
        tenants = (await db.execute(select(Tenant.id).where(Tenant.active))).scalars().all()
    for tenant_id in [t for t in tenants if await jobs.reachable(t)]:
        async with AsyncSessionLocal() as db:
            await set_tenant(db, tenant_id)
            failing, not_due = await jobs.waiting(db)
        for name, job in JOBS.items():
            if name in not_due:
                continue
            async with AsyncSessionLocal() as db:
                await set_tenant(db, tenant_id)
                run = BackgroundJobRun(job_name=name, run_on=local_today(), status="RUNNING")
                db.add(run)
                try:
                    await db.flush()  # the unique key lets only one worker claim today's run
                except IntegrityError:
                    continue
                try:
                    run.summary = await job(db)
                    run.status = "SUCCESS"
                    await db.commit()
                except Exception as exc:  # noqa: BLE001  rolled back, so a later pass retries it
                    await db.rollback()
                    await jobs.failed(tenant_id, name, exc)
                    continue
            if name in failing:
                await jobs.recovered(tenant_id, name)
