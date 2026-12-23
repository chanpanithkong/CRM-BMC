"""Scheduled expiry by category. Anything tied to a contact on legal hold is skipped (FR-144)."""
from datetime import timedelta
from typing import Any

from sqlalchemy import Select, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import Contact, Hold
from app.models.base import utc_now
from app.models.governance import Export, RetentionRule
from app.models.integration import Import, StoredFile
from app.models.platform import Notification
from app.services.storage_service import delete_object

CATEGORIES = ("exports", "imports", "notifications")
_MODELS: dict[str, Any] = {"exports": Export, "imports": Import, "notifications": Notification}


def expired(category: str, days: int) -> Select:
    model = _MODELS[category]
    return select(model).where(model.created_at < utc_now() - timedelta(days=days))


def eligible(category: str, days: int) -> Select:
    """Imports are held while any contact they created is held: the file is that contact's source evidence."""
    stmt = expired(category, days)
    if category == "imports":
        held = select(Contact.import_id).join(Hold, Hold.contact_id == Contact.id).where(Contact.import_id.is_not(None))
        stmt = stmt.where(Import.id.not_in(held))
    return stmt


async def preview(db: AsyncSession, rule: RetentionRule) -> dict[str, int]:
    async def count(stmt: Select) -> int:
        return (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()

    total, removable = await count(expired(rule.category, rule.days)), await count(eligible(rule.category, rule.days))
    return {"expired": total, "eligible": removable, "held": total - removable}


async def apply(db: AsyncSession) -> dict[str, int]:
    """Remove eligible items for every rule. Caller commits."""
    removed: dict[str, int] = {}
    for rule in (await db.execute(select(RetentionRule))).scalars().all():
        rows = (await db.execute(eligible(rule.category, rule.days))).scalars().all()
        for row in rows:
            if rule.category == "exports" and row.file_key:
                await delete_object(row.file_key, row.storage_backend)
            if rule.category == "imports":
                stored = (await db.execute(select(StoredFile).where(StoredFile.file_key == row.file_key))).scalar_one_or_none()
                if stored:
                    await delete_object(stored.file_key, stored.storage_backend)
                    await db.delete(stored)
            await db.execute(delete(type(row)).where(type(row).id == row.id), execution_options={"synchronize_session": False})
        removed[rule.category] = len(rows)
    return removed
