"""Sign-in, sessions and refresh rotation (BR-IAM-01, BR-IAM-02, SEC-02 to SEC-05)."""
import re
import uuid
from datetime import timedelta
from typing import Any, Optional

from fastapi import Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.config import get_settings
from app.core.context import client_ip, correlation_id
from app.core.crypto import mask_address
from app.core.exceptions import AppException, forbidden, unauthorized
from app.core.security import create_token, hash_refresh_token, match_totp, new_refresh_token, verify_password
from app.core.tenancy import set_tenant
from app.models.access import AccessEvent, Branch, Membership, RefreshToken, Tenant, User, UserSession
from app.models.base import utc_now

COOKIE = "crm_refresh"
COOKIE_PATH = "/api/v1/users"
EMAIL = re.compile(r"^[^@\s]+@[^@\s.]+(\.[^@\s.]+)+$")
BULK = {"synchronize_session": False}


def normalize_email(value: str) -> str:
    return value.strip().lower()


def log_event(db: AsyncSession, outcome: str, user_id: Optional[uuid.UUID], login: Optional[str] = None, branch_id: Optional[uuid.UUID] = None) -> None:
    """Store who and what happened. Credentials never reach this function (FR-012)."""
    db.add(
        AccessEvent(
            user_id=user_id, outcome=outcome, branch_id=branch_id, attempted_login=mask_address(login)[:255] if login else None,
            ip_address=client_ip() or None, correlation_id=correlation_id(),
        )
    )


def bad_credentials() -> AppException:
    exc = unauthorized("INVALID_CREDENTIALS", "Workspace, email or password is incorrect")
    exc.detail["error"]["message_km"] = "កន្លែងការងារ អ៊ីមែល ឬពាក្យសម្ងាត់មិនត្រឹមត្រូវ"
    return exc


async def open_memberships(db: AsyncSession, user_id: uuid.UUID) -> list[tuple[Membership, Branch]]:
    stmt = (
        select(Membership, Branch)
        .join(Branch, Branch.id == Membership.branch_id)
        .where(Membership.user_id == user_id, Membership.active, Branch.active)
        .order_by(Branch.branch_code)
    )
    return [tuple(r) for r in (await db.execute(stmt)).all()]


async def register_failure(db: AsyncSession, user: User, outcome: str) -> None:
    s = get_settings()
    values: dict[str, Any] = {"failed_logins": User.failed_logins + 1}
    if user.failed_logins + 1 >= s.LOGIN_MAX_FAILURES:
        values = {"failed_logins": 0, "locked_until": utc_now() + timedelta(minutes=s.LOGIN_LOCK_MINUTES)}
        outcome = "ACCOUNT_LOCKED"
    await db.execute(update(User).where(User.id == user.id).values(**values), execution_options=BULK)
    log_event(db, outcome, user.id, user.login_email)
    await db.commit()


async def check_second_factor(db: AsyncSession, user: User, code: str) -> None:
    step = match_totp(user.mfa_secret or "", code, user.mfa_last_step) if user.mfa_secret else None
    if step is not None:
        # The condition makes a code single-use even when two requests present it together.
        used = await db.execute(
            update(User)
            .where(User.id == user.id, (User.mfa_last_step.is_(None)) | (User.mfa_last_step < step))
            .values(mfa_last_step=step),
            execution_options=BULK,
        )
        if used.rowcount == 1:
            return
    await register_failure(db, user, "MFA_FAILED")
    raise unauthorized("INVALID_MFA", "The authenticator code is not valid. Wait for a new code and try again.")


async def login(db: AsyncSession, workspace: str, email: str, password: str, code: Optional[str], user_agent: str) -> dict[str, Any]:
    tenant = (await db.execute(select(Tenant).where(Tenant.slug == workspace.strip().lower(), Tenant.active))).scalar_one_or_none()
    user = None
    if tenant:
        await set_tenant(db, tenant.id)
        user = (await db.execute(select(User).where(User.login_email == normalize_email(email)))).scalar_one_or_none()
    valid = verify_password(password, user.password_hash if user else None)
    if tenant is None:
        raise bad_credentials()
    if user is None:
        log_event(db, "LOGIN_FAILED", None, email)
        await db.commit()
        raise bad_credentials()
    if user.locked_until and user.locked_until > utc_now():
        log_event(db, "LOGIN_BLOCKED", user.id, email)
        await db.commit()
        raise bad_credentials()
    if not valid:
        await register_failure(db, user, "LOGIN_FAILED")
        raise bad_credentials()
    if not user.active:
        log_event(db, "LOGIN_BLOCKED", user.id, email)
        await db.commit()
        raise bad_credentials()
    memberships = await open_memberships(db, user.id)
    if not memberships:
        log_event(db, "NO_BRANCH_ACCESS", user.id, email)
        await db.commit()
        raise forbidden("You have no active branch in this workspace. Ask your administrator for access.", "NO_BRANCH_ACCESS")

    if user.mfa_enabled:
        if not code:
            return {"mfa_required": True}
        await check_second_factor(db, user, code)
    elif any(m.role in rbac.MFA_ROLES for m, _ in memberships):
        token = create_token("mfa_enroll", tenant.id, user.id, timedelta(minutes=10))
        return {"mfa_enrollment_required": True, "enrollment_token": token}
    return await start_session(db, user, memberships[0][0], user_agent)


async def start_session(db: AsyncSession, user: User, membership: Membership, user_agent: str) -> dict[str, Any]:
    now = utc_now()
    session = UserSession(
        user_id=user.id, membership_id=membership.id, expires_at=now + timedelta(hours=get_settings().SESSION_ABSOLUTE_HOURS),
        ip_address=client_ip() or None, user_agent=user_agent[:255],
    )
    db.add(session)
    await db.flush()
    refresh = await _issue_refresh(db, session)
    await db.execute(
        update(User).where(User.id == user.id).values(failed_logins=0, locked_until=None, last_login_at=now), execution_options=BULK
    )
    log_event(db, "LOGIN_SUCCEEDED", user.id, user.login_email, membership.branch_id)
    await db.commit()
    return {**_access(user, session), "refresh_token": refresh}


async def _issue_refresh(db: AsyncSession, session: UserSession) -> str:
    raw = new_refresh_token(session.tenant_id)
    idle = utc_now() + timedelta(minutes=get_settings().SESSION_IDLE_MINUTES)
    db.add(RefreshToken(session_id=session.id, token_hash=hash_refresh_token(raw), expires_at=min(idle, session.expires_at)))
    return raw


def _access(user: User, session: UserSession) -> dict[str, Any]:
    ttl = timedelta(minutes=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_token("access", user.tenant_id, user.id, ttl, sid=str(session.id))
    return {"access_token": token, "token_type": "bearer", "expires_in": int(ttl.total_seconds()), "user_id": str(user.id)}


async def rotate(db: AsyncSession, user_id: uuid.UUID, raw: Optional[str]) -> dict[str, Any]:
    denied = unauthorized("ERR_TOKEN_EXPIRED", "Your session has ended")
    try:
        await set_tenant(db, uuid.UUID((raw or "").split(".")[0]))
    except ValueError:
        raise denied
    row = (
        await db.execute(
            select(RefreshToken, UserSession, User)
            .join(UserSession, UserSession.id == RefreshToken.session_id)
            .join(User, User.id == UserSession.user_id)
            .where(RefreshToken.token_hash == hash_refresh_token(raw or ""), User.id == user_id)
        )
    ).one_or_none()
    if row is None:
        raise denied
    token, session, user = row
    now = utc_now()
    if session.revoked_at or not user.active or min(token.expires_at, session.expires_at) <= now:
        raise denied
    claimed = await db.execute(
        update(RefreshToken).where(RefreshToken.id == token.id, RefreshToken.used_at.is_(None)).values(used_at=now), execution_options=BULK
    )
    if claimed.rowcount != 1:  # a rotated token came back: assume theft and end the session
        await revoke(db, UserSession.id == session.id)
        log_event(db, "REFRESH_REUSED", user.id)
        await db.commit()
        raise denied
    refresh = await _issue_refresh(db, session)
    await db.commit()
    return {**_access(user, session), "refresh_token": refresh}


async def revoke(db: AsyncSession, *where: Any) -> int:
    stmt = update(UserSession).where(UserSession.revoked_at.is_(None), *where).values(revoked_at=utc_now())
    return (await db.execute(stmt, execution_options=BULK)).rowcount


def deliver(response: Response, result: dict[str, Any]) -> dict[str, Any]:
    """Move the refresh token into an HttpOnly cookie; scripts never see it."""
    raw = result.pop("refresh_token", None)
    response.headers["Cache-Control"] = "no-store"
    if raw:
        s = get_settings()
        response.set_cookie(
            COOKIE, raw, httponly=True, secure=s.COOKIE_SECURE, samesite="strict", path=COOKIE_PATH, max_age=s.SESSION_ABSOLUTE_HOURS * 3600
        )
    return result
