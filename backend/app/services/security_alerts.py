"""Tells the administrators, and the log, about events that may be an attack or a mistake (SEC-24)."""
import logging
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.config import get_settings
from app.core.tenancy import current_tenant
from app.services.notify import notify_role

log = logging.getLogger("crm.security")


async def alert(db: AsyncSession, event: str, title: str, message: str, href: str = "/access-events", topic: Optional[str] = None) -> None:
    """Call before commit. The log line names no person; the notification does."""
    log.warning({"security_event": event, "tenant_id": str(current_tenant(db))})
    await notify_role(db, rbac.ADMIN, title, message[:500], href, topic, "WARNING")


async def exported(db: AsyncSession, who: str, what: str, rows: int) -> None:
    if rows >= get_settings().EXPORT_ALERT_ROWS:
        await alert(db, "large_export", "Large export", f"{who}: {what}, {rows}", "/audit-events")
