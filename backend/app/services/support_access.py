"""SEC-33: how a platform operator gets into a workspace: by request, with the administrator's approval, for a limited time, and in full view.

The operator works as a temporary member of its own. Nobody can sign in as that member with a password.
"""
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.exceptions import unauthorized
from app.core.security import hash_password, hash_refresh_token, new_refresh_token
from app.core.tenancy import set_tenant
from app.models.access import Membership, SupportGrant, Tenant, User, UserSession
from app.models.base import utc_now
from app.services import audit, auth
from app.services.notify import notify_role

# Roles without the second-factor duty (SEC-02): the one-time link is this member's only key.
ROLES = (rbac.STEWARD, rbac.AGENT, rbac.MARKETER, rbac.ANALYST)
MAX_HOURS = 24
LINK_LIFE = timedelta(minutes=10)
OPERATOR = "PLATFORM_OPERATOR"
LINK = "/support-grants"


class SupportError(ValueError):
    pass


def is_open(grant: Optional[SupportGrant]) -> bool:
    return bool(grant and grant.status == "ACTIVE" and grant.expires_at and grant.expires_at > utc_now())


async def grant_of(db: AsyncSession, user: User) -> Optional[SupportGrant]:
    if user.support_grant_id is None:
        return None
    return (await db.execute(select(SupportGrant).where(SupportGrant.id == user.support_grant_id))).scalar_one_or_none()


async def _workspace(db: AsyncSession, slug: str) -> Tenant:
    tenant = (await db.execute(select(Tenant).where(Tenant.slug == slug.strip().lower(), Tenant.active))).scalar_one_or_none()
    if tenant is None:
        raise SupportError(f"No active workspace is called '{slug}'")
    await set_tenant(db, tenant.id)
    return tenant


# ------------------------------------------------------------------ the operator, on the server
async def request(slug: str, operator: str, reason: str) -> uuid.UUID:
    operator, reason = auth.normalize_email(operator), reason.strip()
    if not auth.EMAIL.match(operator) or len(reason) < 10 or len(reason) > 500:
        raise SupportError("Give your email address and a reason of at least 10 characters")
    async with AsyncSessionLocal() as db:
        await _workspace(db, slug)
        grant = SupportGrant(operator=operator, reason=reason, status="REQUESTED")
        db.add(grant)
        await db.flush()
        await notify_role(db, rbac.ADMIN, "Support asks for access", f"{operator}: {reason}"[:500], f"{LINK}?open={grant.id}", f"support:{grant.id}", "WARNING")
        await audit.record(db, audit.outsider(db, None, OPERATOR), "request", "support_grants", grant.id, after={"operator": operator, "status": "REQUESTED"}, reason=reason)
        await db.commit()
        return grant.id


async def sign_in_link(slug: str, operator: str) -> str:
    """Works once, within ten minutes, and only while the administrator's approval lasts."""
    async with AsyncSessionLocal() as db:
        tenant = await _workspace(db, slug)
        stmt = select(SupportGrant).where(SupportGrant.operator == auth.normalize_email(operator), SupportGrant.status == "ACTIVE", SupportGrant.expires_at > utc_now())
        grant = (await db.execute(stmt.order_by(SupportGrant.expires_at.desc()).limit(1).with_for_update())).scalar_one_or_none()
        if grant is None:
            raise SupportError("The workspace's administrator has not approved a request that is still open")
        raw = new_refresh_token(tenant.id)
        grant.token_hash, grant.token_expires_at = hash_refresh_token(raw), utc_now() + LINK_LIFE
        await db.commit()
    return f"{get_settings().PUBLIC_URL.rstrip('/')}/operator#{raw}"


async def redeem(db: AsyncSession, raw: str, user_agent: str) -> dict[str, Any]:
    denied = unauthorized("INVALID_LINK", "This link is not valid, was already used, or its approval has ended")
    try:
        await set_tenant(db, uuid.UUID(raw.split(".")[0]))
    except ValueError:
        raise denied
    now, digest = utc_now(), hash_refresh_token(raw)
    spent = update(SupportGrant).where(
        SupportGrant.token_hash == digest, SupportGrant.token_expires_at > now, SupportGrant.status == "ACTIVE", SupportGrant.expires_at > now,
    ).values(token_hash=None, token_expires_at=None).returning(SupportGrant.id)
    grant_id = (await db.execute(spent, execution_options=auth.BULK)).scalar_one_or_none()
    if grant_id is None:
        raise denied
    grant = (await db.execute(select(SupportGrant).where(SupportGrant.id == grant_id))).scalar_one()
    user = (await db.execute(select(User).where(User.support_grant_id == grant.id, User.active))).scalar_one()
    memberships = await auth.open_memberships(db, user.id)
    if not memberships:
        raise denied
    await notify_role(db, rbac.ADMIN, "Support signed in", grant.operator, f"{LINK}?open={grant.id}", f"support-in:{grant.id}")
    return await auth.start_session(db, user, memberships[0][0], user_agent, until=grant.expires_at)


# ------------------------------------------------------------------ the administrator
async def approve(db: AsyncSession, grant: SupportGrant, by: uuid.UUID, branch_id: uuid.UUID, role: str, hours: int, may_change: bool) -> None:
    grant.status, grant.decided_at, grant.decided_by, grant.expires_at = "ACTIVE", utc_now(), by, utc_now() + timedelta(hours=hours)
    grant.branch_id, grant.role, grant.may_change = branch_id, role, may_change
    user = User(
        login_email=f"support-{grant.id.hex}@operator.invalid", active=True, full_name=f"Support: {grant.operator}"[:255],
        password_hash=hash_password(secrets.token_urlsafe(32)), support_grant_id=grant.id,
    )
    db.add(user)
    await db.flush()
    db.add(Membership(user_id=user.id, branch_id=branch_id, role=role, active=True))


async def end(db: AsyncSession, grant: SupportGrant, at: Optional[datetime] = None) -> None:
    """Closes the member and every session of theirs at once."""
    grant.status, grant.ended_at, grant.token_hash, grant.token_expires_at = "ENDED", at or utc_now(), None, None
    for user in (await db.execute(select(User).where(User.support_grant_id == grant.id))).scalars():
        user.active = False
        await auth.revoke(db, UserSession.user_id == user.id)


async def end_expired(db: AsyncSession) -> int:
    """Daily tidying. Access itself already stopped at the minute the approval ran out."""
    rows = (await db.execute(select(SupportGrant).where(SupportGrant.status == "ACTIVE", SupportGrant.expires_at <= utc_now()).with_for_update())).scalars().all()
    for grant in rows:
        await end(db, grant, grant.expires_at)
        await audit.record(db, audit.system(db, None), "expire", "support_grants", grant.id, {"status": "ACTIVE"}, {"status": "ENDED"})
    return len(rows)


# ------------------------------------------------------------------ every request made with a grant
OWN_SCREENS = ("/api/v1/auth/me", "/api/v1/notifications")


async def log_request(user: Any, grant: SupportGrant, method: str, path: str) -> None:
    """Written and saved before the request runs, so a failed or read-only one is in the trail as well."""
    if path.startswith(OWN_SCREENS):
        return
    async with AsyncSessionLocal() as db:
        await set_tenant(db, user.tenant_id)
        await audit.record(db, user, "support_request", "support_grants", grant.id, after={"method": method, "path": path[:255]})
        await db.commit()
