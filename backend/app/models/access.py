"""M01 Access: tenants, branches, users, memberships, access events, plus sessions."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Integer, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedString
from app.core.database import Base
from app.models.base import LedgerMixin, MasterMixin, TenantMixin, UTCDateTime, UUIDMixin, fk, utc_now


class Tenant(Base, UUIDMixin):
    __tablename__ = "tenants"

    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now, nullable=False)


class Branch(Base, MasterMixin):
    __tablename__ = "branches"
    __table_args__ = (UniqueConstraint("tenant_id", "branch_code", name="uq_branches_code"),)

    branch_code: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Quotes with a larger discount need an independent approver (BR-QTE-02).
    discount_limit_pct: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal(5), server_default="5", nullable=False)
    # A renewal deal is created this many days before an agreement ends (BR-REN-01).
    renewal_notice_days: Mapped[int] = mapped_column(Integer, default=30, server_default="30", nullable=False)


class SupportGrant(Base, MasterMixin):
    """SEC-33: a platform operator's request to look at this workspace. Only its administrator can open it, for a few hours."""

    __tablename__ = "support_grants"
    __table_args__ = (CheckConstraint("status IN ('REQUESTED', 'ACTIVE', 'DECLINED', 'ENDED')", name="ck_support_grants_status"),)

    operator: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    branch_id: Mapped[Optional[uuid.UUID]] = fk("branches.id", nullable=True)
    role: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    may_change: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    decided_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    decided_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    token_hash: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)  # of the sign-in link not used yet
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class User(Base, MasterMixin):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("tenant_id", "login_email", name="uq_users_login_email"),)

    login_email: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_lang: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    temporary_until: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)  # a temporary password does not sign in after this
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mfa_secret: Mapped[Optional[str]] = mapped_column(EncryptedString, nullable=True)
    mfa_last_step: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    support_grant_id: Mapped[Optional[uuid.UUID]] = fk("support_grants.id", nullable=True)  # a platform operator's temporary member


class Membership(Base, MasterMixin):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", "branch_id", name="uq_memberships_user_branch"),)

    user_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    branch_id: Mapped[uuid.UUID] = fk("branches.id", nullable=False)
    role: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AccessEvent(Base, LedgerMixin):
    __tablename__ = "access_events"

    # Null only for a failed login that matched no user in the workspace.
    user_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    outcome: Mapped[str] = mapped_column(String(255), nullable=False)
    attempted_login: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # masked
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)


class UserSession(Base, UUIDMixin, TenantMixin):
    __tablename__ = "user_sessions"

    user_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    membership_id: Mapped[uuid.UUID] = fk("memberships.id", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)  # absolute limit
    revoked_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class RecoveryCode(Base, UUIDMixin, TenantMixin):
    """A single-use stand-in for the authenticator (SEC-02). Only a keyed hash is kept."""

    __tablename__ = "recovery_codes"

    user_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class RefreshToken(Base, UUIDMixin, TenantMixin):
    __tablename__ = "refresh_tokens"

    session_id: Mapped[uuid.UUID] = fk("user_sessions.id", nullable=False, ondelete="CASCADE")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)  # idle limit
    used_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
