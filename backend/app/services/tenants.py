"""Workspace provisioning. There is no public endpoint for it: operators use app.cli."""
import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.security import hash_password, validate_password_strength
from app.core.tenancy import set_tenant
from app.models.access import Branch, Membership, Tenant, User
from app.models.governance import AuditHead
from app.services.auth import EMAIL, normalize_email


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
    if problem := validate_password_strength(password):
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
    admin = User(login_email=email, active=True, full_name=admin_name, password_hash=hash_password(password), must_change_password=must_change)
    db.add_all([AuditHead(seq=0, last_hash="0" * 64), branch, admin])
    await db.flush()
    db.add(Membership(user_id=admin.id, branch_id=branch.id, role=rbac.ADMIN))
    await db.commit()
    return tenant
