"""Daily jobs, once per tenant and local day: retention, audit chain verification, expired technical rows."""
import logging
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
from app.services import audit, quotes, retention
from app.services.notify import notify_role
from app.services.numbering import local_today

log = logging.getLogger("crm.jobs")
BULK = {"synchronize_session": False}


async def _retention(db) -> str:
    removed = await retention.apply(db)
    await db.execute(delete(IdempotencyKey).where(IdempotencyKey.created_at < utc_now() - timedelta(hours=24)), execution_options=BULK)
    await db.execute(delete(RefreshToken).where(RefreshToken.expires_at < utc_now() - timedelta(days=1)), execution_options=BULK)
    return ", ".join(f"{k}: {v} removed" for k, v in removed.items()) or "no rules"


async def _verify(db) -> str:
    broken = await audit.verify_chain(db)
    if broken is None:
        return "intact"
    for role in (rbac.ADMIN, rbac.AUDITOR):
        await notify_role(db, role, "Audit trail verification failed", f"First broken event: {broken}", "/audit-events", "audit-chain", "CRITICAL")
    return f"broken at event {broken}"


async def _expire_quotes(db) -> str:
    return f"{await quotes.expire(db)} expired"


async def _review_holds(db) -> str:
    due = (await db.execute(select(func.count(Hold.id)).where(Hold.released_at.is_(None), Hold.review_on <= local_today()))).scalar_one()
    if due:
        await notify_role(db, rbac.STEWARD, "Legal holds to review", str(due), "/holds?filter=state:ACTIVE", topic="holds-due")
    return f"{due} due"


JOBS = {"quote_expiry": _expire_quotes, "hold_review": _review_holds, "retention": _retention, "audit_verification": _verify}


async def run_daily_jobs() -> None:
    async with AsyncSessionLocal() as db:
        tenants = (await db.execute(select(Tenant.id).where(Tenant.active))).scalars().all()
    for tenant_id in tenants:
        for name, job in JOBS.items():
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
                except Exception:  # noqa: BLE001  rolled back, so the next pass retries it
                    log.exception("Daily job %s failed", name)
                    await db.rollback()
