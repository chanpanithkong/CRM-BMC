"""Tells everyone in every workspace about planned maintenance (NFR-11)."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.tenancy import set_tenant
from app.models.access import Tenant, User
from app.models.base import utc_now
from app.models.platform import Notification

NOTICE = timedelta(hours=72)
TOPIC = "maintenance"


async def announce(start: datetime, minutes: int, urgent: bool = False) -> int:
    """`start` is local time. A new notice replaces an earlier one that is still unread."""
    begins = start.replace(tzinfo=ZoneInfo(get_settings().TZ))
    if minutes < 1:
        raise ValueError("Say how many minutes the work takes")
    if begins <= utc_now():
        raise ValueError("The start is in the past")
    if not urgent and begins - utc_now() < NOTICE:
        raise ValueError("People must hear about it 72 hours ahead. For work that cannot wait, add --urgent")
    ends = begins + timedelta(minutes=minutes)
    text = f"{begins:%Y-%m-%d %H:%M} – {ends:%H:%M}" if ends.date() == begins.date() else f"{begins:%Y-%m-%d %H:%M} – {ends:%Y-%m-%d %H:%M}"
    title, told = "Urgent maintenance" if urgent else "Planned maintenance", 0
    async with AsyncSessionLocal() as db:
        tenants = (await db.execute(select(Tenant.id).where(Tenant.active))).scalars().all()
    for tenant_id in tenants:
        async with AsyncSessionLocal() as db:
            await set_tenant(db, tenant_id)
            old = update(Notification).where(Notification.topic == TOPIC, ~Notification.is_read).values(is_read=True)
            await db.execute(old, execution_options={"synchronize_session": False})
            people = (await db.execute(select(User.id).where(User.active))).scalars().all()
            db.add_all(Notification(user_id=p, title=title, message=text, href="/notifications", topic=TOPIC, severity="WARNING") for p in people)
            await db.commit()
        told += len(people)
    return told
