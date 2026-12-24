"""FR-032: which branch and seller receive a new lead."""
import uuid
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.models.access import Branch, Membership, User
from app.models.sales import Lead, RoutingRule


def _sellers_in_branch() -> Any:
    return (
        select(Membership.branch_id).join(User, User.id == Membership.user_id).join(Branch, Branch.id == Membership.branch_id)
        .where(Membership.role == rbac.SELLER, Membership.active, User.active, Branch.active)
    )


async def choose_rule(db: AsyncSession, source_id: uuid.UUID, owner_id: Optional[uuid.UUID] = None) -> Optional[RoutingRule]:
    """First eligible rule by ascending priority: an active branch with an active seller (this one, when given)."""
    staffed = _sellers_in_branch()
    if owner_id:
        staffed = staffed.where(User.id == owner_id)
    stmt = select(RoutingRule).where(RoutingRule.source_id == source_id, RoutingRule.branch_id.in_(staffed)).order_by(RoutingRule.priority).limit(1)
    return (await db.execute(stmt)).scalar_one_or_none()


async def branch_for(db: AsyncSession, source_id: uuid.UUID, owner_id: uuid.UUID, preferred: uuid.UUID) -> Branch:
    """The routed branch of an owner already known to be an active seller; without a rule, a branch they work in."""
    rule = await choose_rule(db, source_id, owner_id)
    if rule:
        branch_id = rule.branch_id
    else:
        branches = set((await db.execute(_sellers_in_branch().where(User.id == owner_id))).scalars())
        branch_id = preferred if preferred in branches else min(branches)
    return (await db.execute(select(Branch).where(Branch.id == branch_id))).scalar_one()


async def suggest_owner(db: AsyncSession, branch_id: uuid.UUID) -> Optional[User]:
    """The branch's seller with the fewest leads still in progress."""
    load = select(func.count(Lead.id)).where(Lead.owner_id == User.id, Lead.status.in_(("NEW", "QUALIFIED"))).correlate(User).scalar_subquery()
    sellers = select(Membership.user_id).where(Membership.branch_id == branch_id, Membership.role == rbac.SELLER, Membership.active)
    return (await db.execute(select(User).where(User.active, User.id.in_(sellers)).order_by(load, User.full_name, User.id).limit(1))).scalar_one_or_none()
