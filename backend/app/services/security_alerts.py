"""Tells the administrators, and the log, about events that may be an attack or a mistake (SEC-24)."""
import logging
import uuid
from typing import Optional

from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import metrics, rbac
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.tenancy import TenantCrossingError, current_tenant, set_tenant
from app.services.notify import notify_role

log = logging.getLogger("crm.security")


async def alert(db: AsyncSession, event: str, title: str, message: str, href: str = "/access-events", topic: Optional[str] = None) -> None:
    """Call before commit. The log line names no person; the notification does."""
    log.warning({"security_event": event, "tenant_id": str(current_tenant(db))})
    await notify_role(db, rbac.ADMIN, title, message[:500], href, topic, "WARNING")


async def exported(db: AsyncSession, who: str, what: str, rows: int) -> None:
    if rows >= get_settings().EXPORT_ALERT_ROWS:
        await alert(db, "large_export", "Large export", f"{who}: {what}, {rows}", "/audit-events")


def is_crossing(error: BaseException) -> bool:
    """Stopped by the application, or by the row-level security of the database behind it."""
    return isinstance(error, TenantCrossingError) or (isinstance(error, DBAPIError) and "row-level security" in str(error.orig))


async def crossing(tenant_id: Optional[str], error: BaseException) -> None:
    """In its own session, because the failed work is rolled back. Never raises: the caller is already handling an error."""
    if not is_crossing(error):
        return
    metrics.CROSSINGS.inc()
    if tenant_id is None:
        log.warning({"security_event": "workspace_crossing"})
        return
    try:
        async with AsyncSessionLocal() as db:
            await set_tenant(db, uuid.UUID(tenant_id))
            await alert(db, "workspace_crossing", "Access to another workspace was stopped", "", "/audit-events", "workspace_crossing")
            await db.commit()
    except Exception:  # noqa: BLE001
        log.exception("The alert about a workspace crossing was not stored")
