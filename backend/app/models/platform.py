"""Technical tables shared by every module."""
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedString
from app.core.database import Base
from app.models.base import TenantMixin, UTCDateTime, UUIDMixin, fk, utc_now


class DocumentSequence(Base, UUIDMixin, TenantMixin):
    __tablename__ = "document_sequences"
    __table_args__ = (UniqueConstraint("tenant_id", "branch_id", "doc_type", "year", name="uq_document_sequences"),)

    branch_id: Mapped[uuid.UUID] = fk("branches.id", nullable=False)
    doc_type: Mapped[str] = mapped_column(String(20), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    last_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class IdempotencyKey(Base, UUIDMixin, TenantMixin):
    __tablename__ = "idempotency_keys"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", "key", name="uq_idempotency_keys"),)

    user_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    route: Mapped[str] = mapped_column(String(255), nullable=False)
    body_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # null while running
    response: Mapped[Optional[str]] = mapped_column(EncryptedString, nullable=True)


class Notification(Base, UUIDMixin, TenantMixin):
    __tablename__ = "notifications"

    user_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    severity: Mapped[str] = mapped_column(String(10), default="INFO", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    href: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    topic: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)  # dedupes repeats
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)


class JobFailure(Base, UUIDMixin, TenantMixin):
    """One row per job that is failing now. It goes away when the job works again (NFR-16)."""

    __tablename__ = "job_failures"
    __table_args__ = (UniqueConstraint("tenant_id", "job_name", name="uq_job_failures"),)

    job_name: Mapped[str] = mapped_column(String(60), nullable=False)
    failures: Mapped[int] = mapped_column(Integer, nullable=False)
    last_error: Mapped[str] = mapped_column(String(255), nullable=False)
    last_failed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class BackgroundJobRun(Base, UUIDMixin, TenantMixin):
    __tablename__ = "background_job_runs"
    __table_args__ = (UniqueConstraint("tenant_id", "job_name", "run_on", name="uq_background_job_runs"),)

    job_name: Mapped[str] = mapped_column(String(60), nullable=False)
    run_on: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ran_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
