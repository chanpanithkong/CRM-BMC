"""Reference checks and names shared by the modules. The ORM layer keeps every query in the tenant."""
import uuid
from typing import Any, Iterable, Optional

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.models.access import Branch, Membership, User


async def user_names(db: AsyncSession, ids: Iterable[Optional[uuid.UUID]]) -> dict[Optional[uuid.UUID], str]:
    return await names(db, User.id, User.full_name, ids)


async def names(db: AsyncSession, key: Any, label: Any, ids: Iterable[Optional[uuid.UUID]]) -> dict[Optional[uuid.UUID], str]:
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    return {row[0]: row[1] for row in (await db.execute(select(key, label).where(key.in_(wanted)))).all()}


def eligible_sellers(branch_id: Optional[uuid.UUID] = None) -> Select[Any]:
    """Active sales representatives with an active membership in an active branch (FR-006, FR-016)."""
    active = (
        select(Membership.user_id)
        .join(Branch, Branch.id == Membership.branch_id)
        .where(Membership.role == rbac.SELLER, Membership.active, Branch.active)
    )
    if branch_id:
        active = active.where(Branch.id == branch_id)
    return select(User).where(User.active, User.id.in_(active))


def routable_branches() -> Select[Any]:
    """Branches that may receive assignments."""
    return select(Branch).where(Branch.active)
