"""M01 Access: tenants, branches, users, memberships and access events."""
import uuid
from decimal import Decimal
from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.context import client_ip
from app.core.database import get_db
from app.core.deps import CurrentUser, authenticated, require_permission
from app.core.exceptions import conflict, field_error, forbidden, not_found
from app.core.security import validate_password_strength
from app.models.access import AccessEvent, Branch, Membership, Tenant, User, UserSession
from app.services import audit, auth, security_alerts
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, expect_version, ok
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names

# ------------------------------------------------------------------ tenants (API-IAM-001 to 004)
tenants_router = APIRouter(prefix="/tenants", tags=["Tenants"], route_class=IdempotentRoute)


class LoginRequest(Body):
    workspace: str = Field(min_length=1, max_length=255)
    login_email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    totp_code: Optional[str] = Field(default=None, pattern=r"^\d{6}$")
    recovery_code: Optional[str] = Field(default=None, min_length=16, max_length=32)


@tenants_router.post("/login")
async def login(payload: LoginRequest, response: Response, user_agent: Annotated[str, Header()] = "", db: AsyncSession = Depends(get_db)):
    """API-IAM-003, public. BR-IAM-01: a missing second factor yields no tokens."""
    await ratelimit.check(f"auth:{client_ip()}", get_settings().AUTH_RATE_PER_MINUTE)
    result = await auth.login(db, payload.workspace, payload.login_email, payload.password, payload.totp_code, user_agent, payload.recovery_code)
    return ok(auth.deliver(response, result))


class DisableRequest(Versioned):
    user_id: uuid.UUID
    reason: Text255


@tenants_router.post("/disable")
async def disable_member(
    payload: DisableRequest, user: CurrentUser = Depends(require_permission("iam", "manage")), db: AsyncSession = Depends(get_db)
):
    """API-IAM-004, BR-IAM-02: disable a member; every session of theirs stops at its next request."""
    if payload.user_id == user.id:
        raise forbidden("You cannot disable your own account", "SELF_CHANGE")
    member = await users.fetch(db, user, payload.user_id, lock=True)
    expect_version(member, payload.row_version, None)
    member.active = False
    revoked = await auth.revoke(db, UserSession.user_id == member.id)
    auth.log_event(db, "SESSIONS_REVOKED", member.id)
    await audit.record(db, user, "disable", "users", member.id, {"active": True}, {"active": False}, payload.reason)
    await commit(db)
    return ok({**(await _tenant(db, user)), "disabled_user_id": str(member.id), "sessions_revoked": revoked})


async def _tenant(db: AsyncSession, user: CurrentUser, id_: Optional[uuid.UUID] = None) -> dict[str, Any]:
    """Section 16.3: tenant lookups are limited to the workspace the caller signed in to."""
    t = (await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))).scalar_one()
    if id_ is not None and id_ != t.id:
        raise not_found("Tenant")
    return {"id": str(t.id), "slug": t.slug, "display_name": t.display_name, "active": t.active, "created_at": t.created_at.isoformat()}


@tenants_router.get("")
async def list_tenants(user: CurrentUser = Depends(require_permission("iam", "view")), db: AsyncSession = Depends(get_db)):
    """API-IAM-001"""
    return ok([await _tenant(db, user)], page=1, page_size=1, total=1)


@tenants_router.get("/{id}")
async def get_tenant(id: uuid.UUID, user: CurrentUser = Depends(require_permission("iam", "view")), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-IAM-002"""
    return ok(await _tenant(db, user, id))


# ------------------------------------------------------------------ branches (API-IAM-005 to 009)
LimitPct = Annotated[Decimal, Field(ge=0, le=100, decimal_places=4)]
NoticeDays = Annotated[int, Field(ge=1, le=365)]


class BranchCreate(Body):
    branch_code: str = Field(pattern=r"^[A-Z0-9]{1,10}$")
    city: Text255
    active: bool = True
    discount_limit_pct: LimitPct = Decimal(5)
    renewal_notice_days: NoticeDays = 30


class BranchUpdate(Versioned):
    city: Optional[Text255] = None
    active: Optional[bool] = None
    discount_limit_pct: Optional[LimitPct] = None
    renewal_notice_days: Optional[NoticeDays] = None


async def _guard_branch(db: AsyncSession, user: CurrentUser, row: Branch, changes: dict[str, Any]) -> None:
    if changes.get("active") is False and row.id == user.branch_id:
        raise forbidden("Switch to another branch before disabling this one", "SELF_CHANGE")


branches = Resource(
    path="branches", model=Branch, module="iam", label="Branch", api="API-IAM-005–009", fields=("branch_code", "city", "active", "discount_limit_pct", "renewal_notice_days"),
    search=(Branch.branch_code, Branch.city), filters={"active": Branch.active, "city": Branch.city}, sorts=("branch_code", "city"),
    default_sort="branch_code", create=BranchCreate, update=BranchUpdate, before_update=_guard_branch,
    duplicate=("DUPLICATE_BRANCH_CODE", "This branch code is already in use"),
)

# ------------------------------------------------------------------ users (API-IAM-010 to 016)
Lang = Annotated[str, Field(pattern="^(en|km)$")]
Password = Annotated[str, Field(min_length=10, max_length=128)]


def _email(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = auth.normalize_email(value)
    if not auth.EMAIL.match(value):
        raise ValueError("Enter a valid email address")
    return value


class UserCreate(Body):
    login_email: Text255
    active: bool
    full_name: Text255
    password: Password
    preferred_lang: Lang = "en"
    _check_email = field_validator("login_email")(_email)


class UserUpdate(Versioned):
    """No role field: a role is granted only through memberships (FR-008)."""

    login_email: Optional[Text255] = None
    active: Optional[bool] = None
    full_name: Optional[Text255] = None
    password: Optional[Password] = None
    preferred_lang: Optional[Lang] = None
    _check_email = field_validator("login_email")(_email)


def _set_password(values: dict[str, Any], *about: str) -> None:
    password = values.pop("password", None)
    if password is not None:
        if problem := validate_password_strength(password, *about):
            raise field_error("password", problem)
        values.update(auth.temporary_password(password))


async def _new_user(db: AsyncSession, user: CurrentUser, values: dict[str, Any]) -> None:
    _set_password(values, values["login_email"], values["full_name"])


async def _edit_user(db: AsyncSession, user: CurrentUser, row: User, changes: dict[str, Any]) -> None:
    if row.id == user.id and (changes.get("active") is False or "password" in changes):
        raise forbidden("Use My Account to change your own password; you cannot disable yourself", "SELF_CHANGE")
    _set_password(changes, changes.get("login_email") or row.login_email, changes.get("full_name") or row.full_name)


async def _end_sessions(db: AsyncSession, user: CurrentUser, row: User, changes: dict[str, Any]) -> None:
    if changes.get("active") is False or "password_hash" in changes:
        await auth.revoke(db, UserSession.user_id == row.id)
        auth.log_event(db, "SESSIONS_REVOKED", row.id)


users = Resource(
    path="users", model=User, module="iam", label="User", api="API-IAM-010–016",
    fields=("login_email", "active", "full_name", "preferred_lang", "mfa_enabled", "must_change_password", "temporary_until", "last_login_at"),
    search=(User.login_email, User.full_name), filters={"active": User.active}, sorts=("login_email", "full_name"),
    default_sort="full_name", create=UserCreate, update=UserUpdate, before_create=_new_user, before_update=_edit_user,
    after_update=_end_sessions, duplicate=("DUPLICATE_LOGIN_EMAIL", "This login email is already in use"),
)
users_router = APIRouter(prefix="/users", tags=["User"], route_class=IdempotentRoute)


@users_router.post("/{id}/refresh")
async def refresh(
    id: uuid.UUID,  # noqa: A002
    request: Request,
    response: Response,
    origin: Annotated[Optional[str], Header()] = None,
    x_csrf_token: Annotated[Optional[str], Header()] = None,
    db: AsyncSession = Depends(get_db),
):
    """API-IAM-014, public: exchanges the rotating refresh cookie for a new access token."""
    await ratelimit.check(f"refresh:{client_ip()}", get_settings().AUTH_RATE_PER_MINUTE * 4)
    if origin is not None and origin not in get_settings().CORS_ORIGINS:  # SEC-12
        raise forbidden("Request origin is not allowed", "ORIGIN_DENIED")
    token = request.cookies.get(auth.cookie_names()[0])
    auth.require_csrf(token, x_csrf_token)
    return ok(auth.deliver(response, await auth.rotate(db, id, token)))


@users_router.post("/{id}/logout")
async def logout(id: uuid.UUID, response: Response, user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-IAM-015: ends the caller's current session only."""
    if id != user.id:
        raise not_found("User")
    await auth.revoke(db, UserSession.id == user.session.id)
    auth.log_event(db, "LOGOUT", user.id, branch_id=user.branch_id)
    await db.commit()
    auth.forget(response)
    return ok({"logged_out": True})


class ResetFactor(Versioned):
    reason: Text255


@users_router.post("/{id}/reset-mfa")
async def reset_mfa(
    id: uuid.UUID, payload: ResetFactor, user: CurrentUser = Depends(require_permission("iam", "manage")), db: AsyncSession = Depends(get_db)  # noqa: A002
):
    """SEC-02 support action: the reason records how the administrator verified the person."""
    if id == user.id:
        raise forbidden("Another administrator must reset your authenticator", "SELF_CHANGE")
    row = await users.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    row.mfa_enabled, row.mfa_secret, row.mfa_last_step = False, None, None
    await auth.revoke(db, UserSession.user_id == row.id)
    await auth.forget_recovery_codes(db, row.id)
    auth.log_event(db, "MFA_RESET", row.id)
    await security_alerts.alert(db, "mfa_reset", "Authenticator reset", f"{row.login_email} · {user.user.full_name}", f"/users?open={row.id}")
    await audit.record(db, user, "reset_mfa", "users", row.id, reason=payload.reason)
    await commit(db)
    return ok(await users.read_one(db, user, row))


# ------------------------------------------------------------------ memberships (API-IAM-017 to 021)
def _role(value: Optional[str]) -> Optional[str]:
    if value is not None and value not in rbac.ROLE_DEFINITIONS:
        raise ValueError("Unknown role")
    return value


class MembershipCreate(Body):
    user_id: uuid.UUID
    branch_id: uuid.UUID
    role: Text255
    active: bool = True
    _check_role = field_validator("role")(_role)


class MembershipUpdate(Versioned):
    role: Optional[Text255] = None
    active: Optional[bool] = None
    _check_role = field_validator("role")(_role)


async def _new_membership(db: AsyncSession, user: CurrentUser, values: dict[str, Any]) -> None:
    if values["user_id"] == user.id:
        raise forbidden("Another administrator must change your own access", "SELF_CHANGE")
    member = (await db.execute(select(User).where(User.id == values["user_id"]))).scalar_one_or_none()
    if member is None:
        raise field_error("user_id", "User not found in this workspace", "INVALID_REFERENCE")
    if member.support_grant_id:  # SEC-33: only what was approved
        raise conflict("SUPPORT_MEMBER", "This is a support operator. Change the approval under Support access.")
    branch = (await db.execute(select(Branch).where(Branch.id == values["branch_id"]))).scalar_one_or_none()
    if branch is None:
        raise field_error("branch_id", "Branch not found in this workspace", "INVALID_REFERENCE")
    if not branch.active:  # FR-006
        raise field_error("branch_id", "This branch is inactive and cannot receive assignments", "INACTIVE_BRANCH")
    await _tell_about_role(db, user, values["user_id"], None, values["role"])


async def _tell_about_role(db: AsyncSession, user: CurrentUser, member_id: uuid.UUID, before: Optional[str], after: str) -> None:
    """SEC-24. Role codes, so that both languages read the same."""
    who = (await db.execute(select(User.login_email).where(User.id == member_id))).scalar_one()
    await security_alerts.alert(db, "role_change", "Role given or changed", f"{who}: {before or '-'} → {after} · {user.user.full_name}", "/memberships")


async def _edit_membership(db: AsyncSession, user: CurrentUser, row: Membership, changes: dict[str, Any]) -> None:
    if row.user_id == user.id:
        raise forbidden("Another administrator must change your own access", "SELF_CHANGE")
    if changes.get("role", row.role) != row.role:
        if (await db.execute(select(User.support_grant_id).where(User.id == row.user_id))).scalar_one():
            raise conflict("SUPPORT_MEMBER", "This is a support operator. Change the approval under Support access.")
        await _tell_about_role(db, user, row.user_id, row.role, changes["role"])
    if changes.get("active") and not row.active:
        branch = (await db.execute(select(Branch).where(Branch.id == row.branch_id))).scalar_one()
        if not branch.active:
            raise field_error("active", "This branch is inactive and cannot receive assignments", "INACTIVE_BRANCH")


async def _revoke_membership(db: AsyncSession, user: CurrentUser, row: Membership, changes: dict[str, Any]) -> None:
    # A new role may demand a second factor, so the member signs in again.
    await auth.revoke(db, UserSession.membership_id == row.id)


async def _membership_names(db: AsyncSession, user: CurrentUser, rows) -> list[dict[str, Any]]:
    people = await user_names(db, {r.user_id for r in rows})
    codes = await names(db, Branch.id, Branch.branch_code, {r.branch_id for r in rows})
    return [{"user_name": people.get(r.user_id), "branch_code": codes.get(r.branch_id)} for r in rows]


memberships = Resource(
    path="memberships", model=Membership, module="iam", label="Membership", api="API-IAM-017–021",
    fields=("user_id", "branch_id", "role", "active"),
    filters={"user_id": Membership.user_id, "branch_id": Membership.branch_id, "role": Membership.role, "active": Membership.active},
    sorts=("role",), create=MembershipCreate, update=MembershipUpdate, before_create=_new_membership, before_update=_edit_membership,
    after_update=_revoke_membership, enrich=_membership_names, duplicate=("DUPLICATE_MEMBERSHIP", "This user already belongs to this branch"),
)


# ------------------------------------------------------------------ access events (API-IAM-022, 023)
async def _event_names(db: AsyncSession, user: CurrentUser, rows) -> list[dict[str, Any]]:
    people = await user_names(db, {r.user_id for r in rows})
    return [{"user_name": people.get(r.user_id)} for r in rows]


access_events = Resource(
    path="access-events", model=AccessEvent, module="iam", label="Access event", api="API-IAM-022–023", versioned=False,
    fields=("user_id", "outcome", "attempted_login", "ip_address", "correlation_id"), search=(AccessEvent.outcome, AccessEvent.attempted_login),
    filters={"user_id": AccessEvent.user_id, "outcome": AccessEvent.outcome}, sorts=("outcome",), enrich=_event_names,
)


@tenants_router.get("/catalogue/roles", include_in_schema=False)
async def roles(user: CurrentUser = Depends(require_permission("iam", "view"))):
    return ok([{"code": c, "name_en": n[0], "name_km": n[1], "description": n[2], "permissions": rbac.MATRIX[c]} for c, n in rbac.ROLE_DEFINITIONS.items()])


routers = [tenants_router, build_router(branches), build_router(users, users_router), build_router(memberships), build_router(access_events)]
