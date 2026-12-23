from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.access import Membership, User
from app.models.platform import Notification


async def notify_role(
    db: AsyncSession, role: str, title: str, message: str = "", href: Optional[str] = None, topic: Optional[str] = None, severity: str = "INFO"
) -> int:
    """One notification per active member holding the role. An unread one on the same topic is not repeated."""
    members = select(Membership.user_id).where(Membership.role == role, Membership.active)
    ids = set((await db.execute(select(User.id).where(User.active, User.id.in_(members)))).scalars())
    if topic:
        stmt = select(Notification.user_id).where(Notification.topic == topic, ~Notification.is_read)
        ids -= set((await db.execute(stmt)).scalars())
    db.add_all(Notification(user_id=i, title=title, message=message, href=href, topic=topic, severity=severity) for i in ids)
    return len(ids)
