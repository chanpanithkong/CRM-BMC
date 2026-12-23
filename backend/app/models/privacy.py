"""M07 Preferences (holds live in accounts.py: retention needed them in Phase 1)."""
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Date, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import DocMixin, LedgerMixin, MasterMixin, UTCDateTime, fk
from app.models.sales import _doc


class Preference(Base, MasterMixin):
    """The current decision for one address and purpose. Its past is in proofs, withdrawals and the audit trail."""

    __tablename__ = "preferences"
    __table_args__ = (
        UniqueConstraint("tenant_id", "channel_id", "purpose", name="uq_preferences_purpose"),
        CheckConstraint("decision IN ('GRANTED', 'DENIED', 'WITHDRAWN')", name="ck_preferences_decision"),
        CheckConstraint("erasure IN ('REDACTED', 'DEFERRED')", name="ck_preferences_erasure"),
    )

    channel_id: Mapped[uuid.UUID] = fk("channels.id", nullable=False)
    purpose: Mapped[str] = mapped_column(String(255), nullable=False)
    decision: Mapped[str] = mapped_column(String(255), nullable=False)
    effective: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    erasure: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)


class Proof(Base, LedgerMixin):
    __tablename__ = "proofs"

    preference_id: Mapped[uuid.UUID] = fk("preferences.id", nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    captured: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Withdrawal(Base, LedgerMixin):
    __tablename__ = "withdrawals"

    preference_id: Mapped[uuid.UUID] = fk("preferences.id", nullable=False)
    received: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    origin: Mapped[str] = mapped_column(String(255), nullable=False)


class PrivacyRequest(Base, DocMixin):
    __tablename__ = "privacy_requests"
    __table_args__ = (
        *_doc("privacy_requests", "OPEN", "VERIFIED", "COMPLETED"),
        CheckConstraint("request_type IN ('ACCESS', 'CORRECTION', 'ERASURE')", name="ck_privacy_requests_type"),
    )

    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    request_type: Mapped[str] = mapped_column(String(255), nullable=False)
    deadline: Mapped[date] = mapped_column(Date, nullable=False)
    identity_check: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # how the requester proved who they are
    deferred_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)  # erasure stopped by a legal hold
