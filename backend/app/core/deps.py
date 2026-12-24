import uuid
from typing import Awaitable, Callable

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import forbidden, unauthorized
from app.core.security import decode_token
from app.core.tenancy import set_tenant
from app.models.access import Branch, Membership, SupportGrant, User, UserSession
from app.models.base import utc_now
from app.services import idempotency, support_access

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser:
    """The verified caller, acting in one branch with the role that branch's membership grants."""

    def __init__(self, user: User, session: UserSession, membership: Membership, branch: Branch, grant: SupportGrant | None = None):
        self.user, self.session, self.membership, self.branch = user, session, membership, branch
        self.id: uuid.UUID = user.id
        self.tenant_id: uuid.UUID = user.tenant_id
        self.branch_id: uuid.UUID = branch.id
        self.role: str = membership.role
        self.grant = grant  # set for a platform operator (SEC-33)

    def can(self, module: str, action: str) -> bool:
        if self.grant and not self.grant.may_change and action != "view":
            return False
        return rbac.is_allowed(self.role, module, action)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    if credentials is None:
        raise unauthorized("ERR_TOKEN_EXPIRED", "Sign in to continue")
    try:
        claims = decode_token(credentials.credentials, "access")
        tenant_id, user_id, session_id = (uuid.UUID(claims[k]) for k in ("tid", "sub", "sid"))
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized("ERR_TOKEN_EXPIRED", "Your session has expired")
    await set_tenant(db, tenant_id)
    # Checked on every request, so disabling a member or a branch takes effect at once (BR-IAM-02).
    row = (
        await db.execute(
            select(User, UserSession, Membership, Branch)
            .join(UserSession, UserSession.user_id == User.id)
            .join(Membership, Membership.id == UserSession.membership_id)
            .join(Branch, Branch.id == Membership.branch_id)
            .where(
                User.id == user_id, User.active, UserSession.id == session_id, UserSession.revoked_at.is_(None),
                UserSession.expires_at > utc_now(), Membership.active, Branch.active,
            )
        )
    ).one_or_none()
    if row is None:
        raise unauthorized("ERR_TOKEN_EXPIRED", "Your session has ended")
    db.info["user_id"] = user_id
    await ratelimit.check(f"user:{user_id}", get_settings().USER_RATE_PER_MINUTE)
    if row.User.support_grant_id is None:
        return CurrentUser(*row)
    grant = await support_access.grant_of(db, row.User)
    if grant is None or not support_access.is_open(grant):
        raise unauthorized("ERR_TOKEN_EXPIRED", "The approval of this support access has ended")
    operator = CurrentUser(*row, grant)
    await support_access.log_request(operator, grant, request.method, request.url.path)
    return operator


async def authenticated(request: Request, user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Any signed-in member; for endpoints that only touch the caller's own data."""
    await idempotency.begin(request, user.tenant_id, user.id)
    return user


def require_permission(module: str, action: str) -> Callable[..., Awaitable[CurrentUser]]:
    async def checker(request: Request, user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.user.must_change_password:
            raise forbidden("Change your temporary password before continuing", "PASSWORD_CHANGE_REQUIRED")
        if not user.can(module, action):
            raise forbidden(f"Your role does not allow '{action}' on {rbac.MODULES[module]}")
        await idempotency.begin(request, user.tenant_id, user.id)
        return user

    checker.permission = (module, action)  # type: ignore[attr-defined]  # read by the route audit test
    return checker
