"""The caller's own identity: profile, second-factor enrollment, branch switch, password."""
import uuid
from typing import Annotated, Any, Optional

import jwt
import segno
from fastapi import APIRouter, Depends, Header, Response
from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.context import client_ip
from app.core.database import get_db
from app.core.deps import CurrentUser, authenticated
from app.core.exceptions import conflict, field_error, forbidden, not_found, unauthorized
from app.core.security import build_totp_uri, decode_token, generate_totp_secret, hash_password, validate_password_strength, verify_password
from app.core.tenancy import set_tenant
from app.models.access import Tenant, User, UserSession
from app.models.base import utc_now
from app.services import audit, auth
from app.services.crud import Body, ok, plain
from app.services.idempotency import IdempotentRoute
from app.services.rates import current_rate

router = APIRouter(prefix="/auth", tags=["Identity"], route_class=IdempotentRoute)


async def profile(db: AsyncSession, user: CurrentUser) -> dict[str, Any]:
    tenant = (await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))).scalar_one()
    rate = await current_rate(db)
    u, role = user.user, rbac.ROLE_DEFINITIONS[user.role]
    return {
        "id": str(u.id), "login_email": u.login_email, "full_name": u.full_name, "preferred_lang": u.preferred_lang,
        "must_change_password": u.must_change_password, "mfa_enabled": u.mfa_enabled,
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "display_name": tenant.display_name},
        "branch_id": str(user.branch_id), "role": user.role, "role_name_en": role[0], "role_name_km": role[1],
        "permissions": {m: {a: user.can(m, a) for a in allowed} for m, allowed in rbac.permissions_for(user.role).items()},
        "support": {"operator": user.grant.operator, "expires_at": plain(user.grant.expires_at), "may_change": user.grant.may_change} if user.grant else None,
        "branches": [
            {"id": str(b.id), "branch_code": b.branch_code, "city": b.city, "role": m.role} for m, b in await auth.open_memberships(db, u.id)
        ],
        "recovery_codes_left": await auth.recovery_codes_left(db, u.id) if u.mfa_enabled else None,
        "khr_per_usd": str(rate.khr_per_usd.normalize()) if rate else None,
    }


@router.get("/me")
async def me(user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    return ok(await profile(db, user))


class Language(Body):
    preferred_lang: str = Field(pattern="^(en|km)$")


@router.patch("/me/language")
async def set_language(payload: Language, user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    await db.execute(update(User).where(User.id == user.id).values(preferred_lang=payload.preferred_lang), execution_options=auth.BULK)
    await db.commit()
    return ok({"preferred_lang": payload.preferred_lang})


class SwitchBranch(Body):
    branch_id: uuid.UUID


@router.post("/switch-branch")
async def switch_branch(payload: SwitchBranch, user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    """FR-010: membership is checked before every switch."""
    target = next((m for m, b in await auth.open_memberships(db, user.id) if b.id == payload.branch_id), None)
    if target is None:
        auth.log_event(db, "BRANCH_DENIED", user.id)
        await db.commit()
        raise forbidden("You are not a member of that branch", "BRANCH_ACCESS_DENIED")
    if target.role in rbac.MFA_ROLES and not user.user.mfa_enabled:
        raise forbidden("Sign in again to set up your authenticator for this branch", "MFA_REQUIRED")
    await db.execute(update(UserSession).where(UserSession.id == user.session.id).values(membership_id=target.id), execution_options=auth.BULK)
    auth.log_event(db, "BRANCH_SWITCHED", user.id, branch_id=payload.branch_id)
    await db.commit()
    return ok({"branch_id": str(payload.branch_id), "role": target.role})


class ChangePassword(Body):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


@router.post("/change-password")
async def change_password(payload: ChangePassword, user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    await ratelimit.check(f"password:{user.id}", 10)
    if not verify_password(payload.current_password, user.user.password_hash):
        raise field_error("current_password", "Current password is incorrect", "INVALID_CREDENTIALS")
    if payload.new_password == payload.current_password:
        raise field_error("new_password", "Choose a password you have not used")
    if problem := validate_password_strength(payload.new_password, user.user.login_email, user.user.full_name):
        raise field_error("new_password", problem)
    user.user.password_hash, user.user.must_change_password = hash_password(payload.new_password), False
    user.user.temporary_until = None
    await auth.revoke(db, UserSession.user_id == user.id, UserSession.id != user.session.id)
    await audit.record(db, user, "change_password", "users", user.id)
    await db.commit()
    return ok({"changed": True})


@router.get("/sessions")
async def my_sessions(user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    """SEC-04: where the caller is signed in."""
    return ok([
        {"id": str(s.id), "current": s.id == user.session.id, "created_at": plain(s.created_at), "last_seen_at": plain(seen), "ip_address": s.ip_address, "user_agent": s.user_agent}
        for s, seen in await auth.open_sessions(db, user.id)
    ])


class EndSessions(Body):
    current_password: str = Field(min_length=1, max_length=128)
    session_id: Optional[uuid.UUID] = None  # none: all others


@router.post("/sessions/end")
async def end_sessions(payload: EndSessions, user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    """The password proves that it is the person, not somebody at an unlocked screen. The caller's own session ends with sign-out."""
    await ratelimit.check(f"password:{user.id}", 10)
    if not verify_password(payload.current_password, user.user.password_hash):
        raise field_error("current_password", "Current password is incorrect", "INVALID_CREDENTIALS")
    where = [UserSession.user_id == user.id, UserSession.id != user.session.id, UserSession.expires_at > utc_now()]
    if payload.session_id:
        where.append(UserSession.id == payload.session_id)
    ended = await auth.revoke(db, *where)
    if payload.session_id and not ended:
        raise not_found("Session")
    if ended:
        auth.log_event(db, "SESSIONS_REVOKED", user.id)
        await audit.record(db, user, "end_sessions", "users", user.id)
        await db.commit()
    return ok({"ended": ended})


class Enrollment(Body):
    enrollment_token: str = Field(max_length=2000)


class ConfirmEnrollment(Enrollment):
    code: str = Field(pattern=r"^\d{6}$")


async def _enrolling(db: AsyncSession, token: str) -> User:
    await ratelimit.check(f"auth:{client_ip()}", get_settings().AUTH_RATE_PER_MINUTE)
    try:
        claims = decode_token(token, "mfa_enroll")
    except jwt.InvalidTokenError:
        raise unauthorized("ERR_TOKEN_EXPIRED", "This setup step has expired. Sign in again.")
    await set_tenant(db, uuid.UUID(claims["tid"]))
    user = (await db.execute(select(User).where(User.id == uuid.UUID(claims["sub"]), User.active))).scalar_one_or_none()
    if user is None:
        raise unauthorized()
    if user.mfa_enabled:
        raise conflict("INVALID_STATE", "An authenticator is already set up. Sign in with its code.")
    return user


@router.post("/mfa/enroll")
async def enroll(payload: Enrollment, response: Response, db: AsyncSession = Depends(get_db)):
    """Public; needs the short-lived token that a correct password returns. Grants no access."""
    user = await _enrolling(db, payload.enrollment_token)
    secret = generate_totp_secret()
    await db.execute(update(User).where(User.id == user.id).values(mfa_secret=secret), execution_options=auth.BULK)
    await db.commit()
    response.headers["Cache-Control"] = "no-store"
    uri = build_totp_uri(user.login_email, secret)
    return ok({"secret": secret, "otpauth_uri": uri, "qr": segno.make(uri).svg_data_uri(scale=5, border=2)})


@router.post("/mfa/confirm")
async def confirm(
    payload: ConfirmEnrollment, response: Response, user_agent: Annotated[str, Header()] = "", db: AsyncSession = Depends(get_db)
):
    user = await _enrolling(db, payload.enrollment_token)
    await auth.check_second_factor(db, user, payload.code)
    await db.execute(update(User).where(User.id == user.id).values(mfa_enabled=True), execution_options=auth.BULK)
    memberships = await auth.open_memberships(db, user.id)
    if not memberships:
        raise forbidden("You have no active branch in this workspace", "NO_BRANCH_ACCESS")
    auth.log_event(db, "MFA_ENROLLED", user.id)
    codes = await auth.new_recovery_codes(db, user.id)
    return ok({**auth.deliver(response, await auth.start_session(db, user, memberships[0][0], user_agent)), "recovery_codes": codes})


# No Idempotency-Key here: a replay would need the codes kept in readable form.
codes_router = APIRouter(prefix="/auth", tags=["Identity"])


class NewCodes(Body):
    code: str = Field(pattern=r"^\d{6}$")


@codes_router.post("/recovery-codes")
async def renew_recovery_codes(payload: NewCodes, response: Response, user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    """SEC-02: a current authenticator code proves it is the person; shown once."""
    await ratelimit.check(f"password:{user.id}", 10)
    if not user.user.mfa_enabled:
        raise conflict("INVALID_STATE", "Set up an authenticator first")
    await auth.check_second_factor(db, user.user, payload.code)
    codes = await auth.new_recovery_codes(db, user.id)
    auth.log_event(db, "RECOVERY_CODES_RENEWED", user.id)
    await audit.record(db, user, "new_recovery_codes", "users", user.id)
    await db.commit()
    response.headers["Cache-Control"] = "no-store"
    return ok({"recovery_codes": codes})


routers = [router, codes_router]
