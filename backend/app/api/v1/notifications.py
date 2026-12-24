import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser, authenticated
from app.core.exceptions import not_found
from app.models.platform import Notification
from app.services.crud import dump, ok

router = APIRouter(prefix="/notifications", tags=["Notifications"])
BULK = {"synchronize_session": False}


@router.get("")
async def list_notifications(unread_only: bool = False, user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    mine = select(Notification).where(Notification.user_id == user.id)
    unread = (await db.execute(select(func.count()).select_from(mine.where(~Notification.is_read).subquery()))).scalar_one()
    if unread_only:
        mine = mine.where(~Notification.is_read)
    rows = (await db.execute(mine.order_by(Notification.created_at.desc()).limit(100))).scalars()
    return ok({"items": [dump(n, "id", "severity", "title", "message", "href", "is_read", "created_at") for n in rows], "unread": unread})


@router.post("/read-all")
async def read_all(user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    done = await db.execute(update(Notification).where(Notification.user_id == user.id, ~Notification.is_read).values(is_read=True), execution_options=BULK)
    await db.commit()
    return ok({"updated": done.rowcount})  # type: ignore[attr-defined]


@router.post("/{id}/read")
async def read_one(id: uuid.UUID, user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):  # noqa: A002
    done = await db.execute(update(Notification).where(Notification.id == id, Notification.user_id == user.id).values(is_read=True), execution_options=BULK)
    if done.rowcount == 0:  # type: ignore[attr-defined]
        raise not_found("Notification")
    await db.commit()
    return ok({"id": str(id), "is_read": True})
