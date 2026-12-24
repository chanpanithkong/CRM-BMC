"""Record scope and reference checks shared by leads, pipeline and activities (section 16.3)."""
import uuid
from typing import Any, Sequence

from sqlalchemy import or_, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.accounts import visible_accounts
from app.core import rbac
from app.core.deps import CurrentUser
from app.core.exceptions import conflict, field_error
from app.models.access import Branch, Membership, User
from app.models.accounts import Contact
from app.services import contacts as contact_service
from app.services.crud import like, ok


def own_documents(model: Any):
    """Sellers see the records assigned to them; managers see their branch."""

    def scope(stmt, user: CurrentUser):
        if user.role == rbac.SELLER:
            return stmt.where(model.owner_id == user.id)
        return stmt.where(model.branch_id == user.branch_id)

    return scope


def visible_people(user: CurrentUser):
    """Contacts of the caller's accounts, including those merged into one of them."""
    mine = Contact.account_id.in_(visible_accounts(user))
    return select(Contact.id).where(or_(mine, Contact.merged_into_id.in_(select(Contact.id).where(mine))))


def by_contact(model: Any):
    """The same people as visible_people, as two plain lists: PostgreSQL can then follow the index of each (NFR-06)."""

    def scope(stmt, user: CurrentUser):
        mine = select(Contact.id).where(Contact.account_id.in_(visible_accounts(user)))
        return stmt.where(model.contact_id.in_(union_all(mine, select(Contact.id).where(Contact.merged_into_id.in_(mine)))))

    return scope


def as_uuid(name: str, raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise field_error("filter", f"'{raw}' is not a valid value for {name}")


def through_merge(column: Any):
    """Filter on a contact that also finds what is still attached to contacts merged into it."""

    def condition(raw: str):
        cid = as_uuid("contact_id", raw)
        return column.in_(select(Contact.id).where(or_(Contact.id == cid, Contact.merged_into_id == cid)))

    return condition


async def require_contact(db: AsyncSession, user: CurrentUser, contact_id: uuid.UUID) -> Contact:
    """The contact itself, or the survivor when it was merged."""
    stmt = visible_people(user).with_only_columns(Contact).where(Contact.id == contact_id)
    contact = (await db.execute(stmt)).scalar_one_or_none()
    if contact is not None and contact.merged_into_id is not None:
        contact = await contact_service.resolve(db, contact)
        if (await db.execute(visible_people(user).where(Contact.id == contact.id))).scalar_one_or_none() is None:
            contact = None  # merged into an account the caller does not work on
    if contact is None:
        raise field_error("contact_id", "Contact not found in your scope", "INVALID_REFERENCE")
    if contact.redacted_at is not None:
        raise conflict("INVALID_STATE", "This contact was erased")
    return contact


def assignees(user: CurrentUser, roles: Sequence[str] = (rbac.SELLER,), any_branch: bool = False):
    """Who the caller may assign work to: a seller only themselves, a manager the members of the branch."""
    active = (
        select(Membership.user_id).join(Branch, Branch.id == Membership.branch_id)
        .where(Membership.role.in_(roles), Membership.active, Branch.active)
    )
    if not any_branch:
        active = active.where(Branch.id == user.branch_id)
    stmt = select(User).where(User.active, User.id.in_(active))
    return stmt.where(User.id == user.id) if user.role == rbac.SELLER else stmt


async def require_assignee(db: AsyncSession, stmt, owner_id: uuid.UUID, name: str = "owner_id") -> None:
    if (await db.execute(stmt.where(User.id == owner_id))).scalar_one_or_none() is None:
        raise field_error(name, "Choose an active member you may assign this to", "INELIGIBLE_OWNER")


async def choices(db: AsyncSession, stmt, q: str) -> dict[str, Any]:
    stmt = stmt.where(User.full_name.ilike(like(q.strip()), escape="\\")).order_by(User.full_name).limit(20)
    return ok([{"id": str(u.id), "full_name": u.full_name} for u in (await db.execute(stmt)).scalars()])
