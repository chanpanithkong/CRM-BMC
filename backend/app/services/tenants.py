"""Workspace provisioning. There is no public endpoint for it: operators use app.cli."""
import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.security import hash_password, validate_password_strength
from app.core.tenancy import set_tenant
from app.models.access import Branch, Membership, Tenant, User, UserSession
from app.models.governance import AuditHead
from app.models.platform import Notification
from app.services.auth import EMAIL, log_event, normalize_email, revoke, temporary_password


class ProvisioningError(ValueError):
    pass


async def provision(
    db: AsyncSession, slug: str, display_name: str, branch_code: str, city: str, admin_email: str, admin_name: str, password: str, must_change: bool = True
) -> Tenant:
    """Create a workspace with its first branch and administrator, or nothing at all. Commits."""
    slug, email = slug.strip().lower(), normalize_email(admin_email)
    if not re.match(r"^[a-z0-9][a-z0-9-]{1,62}$", slug):
        raise ProvisioningError("The slug may use lower-case letters, digits and hyphens")
    if not EMAIL.match(email):
        raise ProvisioningError("Enter a valid administrator email")
    if problem := validate_password_strength(password, *((email, admin_name, slug) if must_change else ())):
        raise ProvisioningError(problem)
    taken = ProvisioningError(f"The slug '{slug}' is already in use")
    if (await db.execute(select(Tenant.id).where(Tenant.slug == slug))).scalar_one_or_none():
        raise taken
    tenant = Tenant(slug=slug, display_name=display_name)
    db.add(tenant)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise taken
    await set_tenant(db, tenant.id)
    branch = Branch(branch_code=branch_code, city=city)
    admin = User(login_email=email, active=True, full_name=admin_name, **(temporary_password(password) if must_change else {"password_hash": hash_password(password)}))
    db.add_all([AuditHead(seq=0, last_hash="0" * 64), branch, admin])
    await db.flush()
    db.add(Membership(user_id=admin.id, branch_id=branch.id, role=rbac.ADMIN))
    await db.commit()
    return tenant


async def reset_password(db: AsyncSession, slug: str, login_email: str, password: str) -> None:
    """For a workspace whose only administrator cannot sign in any more. The authenticator stays as it is. Commits."""
    tenant = (await db.execute(select(Tenant).where(Tenant.slug == slug.strip().lower()))).scalar_one_or_none()
    user = None
    if tenant:
        await set_tenant(db, tenant.id)
        user = (await db.execute(select(User).where(User.login_email == normalize_email(login_email), User.active, User.support_grant_id.is_(None)))).scalar_one_or_none()
    if tenant is None or user is None:
        raise ProvisioningError("No active person with this email in this workspace")
    if problem := validate_password_strength(password, user.login_email, user.full_name, tenant.slug):
        raise ProvisioningError(problem)
    for name, value in {**temporary_password(password), "failed_logins": 0, "locked_until": None}.items():
        setattr(user, name, value)
    await revoke(db, UserSession.user_id == user.id)
    log_event(db, "PASSWORD_RESET_BY_OPERATOR", user.id, user.login_email)
    db.add(Notification(user_id=user.id, severity="WARNING", title="An operator gave you a new temporary password", message="If you did not ask for it, tell the people who run this system.", href="/account"))
    await db.commit()
