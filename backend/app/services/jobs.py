"""What happens when a background job fails: a longer wait after each failure, and an alert after the third (NFR-16)."""
import logging
import uuid
from datetime import timedelta

from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.core import metrics, rbac
from app.core.database import AsyncSessionLocal, dedicated
from app.core.tenancy import set_tenant
from app.models.base import utc_now
from app.models.platform import JobFailure
from app.services import security_alerts
from app.services.notify import notify_role

log = logging.getLogger("crm.jobs")
ALERT_AFTER = 3
LONGEST_WAIT = 60  # minutes


async def waiting(db: AsyncSession) -> tuple[set[str], set[str]]:
    """Jobs that failed last time, and those of them whose next attempt is not due yet."""
    rows = (await db.execute(select(JobFailure))).scalars().all()
    return {r.job_name for r in rows}, {r.job_name for r in rows if r.next_attempt_at > utc_now()}


async def reachable(tenant_id: uuid.UUID) -> bool:
    """The own database of one workspace (NFR-18) may be down. The work of all others goes on."""
    if (own := dedicated.get(tenant_id)) is None:
        return True
    try:
        async with own.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        log.exception("The database of workspace %s cannot be reached", tenant_id)
        return False


async def failed(tenant_id: uuid.UUID, name: str, error: Exception) -> None:
    """Runs in its own session: the failed job's work is rolled back, this record is not."""
    log.error("Job %s failed", name, exc_info=error)
    metrics.JOB_FAILURES.labels(name).inc()
    await security_alerts.crossing(str(tenant_id), error)
    async with AsyncSessionLocal() as db:
        await set_tenant(db, tenant_id)
        row = (await db.execute(select(JobFailure).where(JobFailure.job_name == name).with_for_update())).scalar_one_or_none()
        if row is None:
            row = JobFailure(job_name=name, failures=0)
            db.add(row)
        row.failures += 1
        row.last_error, row.last_failed_at = type(error).__name__, utc_now()
        row.next_attempt_at = utc_now() + timedelta(minutes=min(2 ** (row.failures - 1), LONGEST_WAIT))
        if row.failures == ALERT_AFTER:
            await notify_role(db, rbac.ADMIN, "Background work keeps failing", f"{name}: {row.last_error}", "/jobs", f"job:{name}", "CRITICAL")
        try:
            await db.commit()
        except (IntegrityError, StaleDataError):  # another process recorded the same failure
            await db.rollback()


async def recovered(tenant_id: uuid.UUID, name: str) -> None:
    async with AsyncSessionLocal() as db:
        await set_tenant(db, tenant_id)
        await db.execute(delete(JobFailure).where(JobFailure.job_name == name), execution_options={"synchronize_session": False})
        await db.commit()
