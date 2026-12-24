"""M12 Governance: audit evidence, controlled exports, rates, taxes and retention."""
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import Date, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, LedgerMixin, MasterMixin, TenantMixin, UTCDateTime, UUIDMixin, fk


class AuditEvent(Base, LedgerMixin):
    __tablename__ = "audit_events"
    __table_args__ = (UniqueConstraint("tenant_id", "seq", name="uq_audit_events_seq"),)

    actor_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)  # null: scheduled work (role SYSTEM)
    action: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    object_ref: Mapped[str] = mapped_column(String(255), nullable=False, index=True)  # "<table>:<uuid>"
    correlation_id: Mapped[str] = mapped_column(String(255), nullable=False)
    role_code: Mapped[str] = mapped_column(String(40), nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    before: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)  # masked
    after: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)  # masked
    # SEC-23: per-tenant hash chain
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    row_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class AuditHead(Base, UUIDMixin, TenantMixin):
    """Last link of each tenant's audit chain; updating it serializes audit writes."""

    __tablename__ = "audit_heads"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_audit_heads_tenant"),)

    seq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_hash: Mapped[str] = mapped_column(String(64), default="0" * 64, nullable=False)


class Export(Base, MasterMixin):
    """An administrator's approval for one reviewer to extract audit evidence for a stated purpose."""

    __tablename__ = "exports"

    requester_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    purpose: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    window_from: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    window_to: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    file_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    storage_backend: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class RateCard(Base, MasterMixin):
    __tablename__ = "rate_cards"
    __table_args__ = (UniqueConstraint("tenant_id", "effective", name="uq_rate_cards_effective"),)

    effective: Mapped[date] = mapped_column(Date, nullable=False)
    khr_per_usd: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)


class TaxCode(Base, MasterMixin):
    __tablename__ = "tax_codes"
    __table_args__ = (UniqueConstraint("tenant_id", "label", "effective", name="uq_tax_codes_label_effective"),)

    label: Mapped[str] = mapped_column(String(255), nullable=False)
    percent: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    effective: Mapped[date] = mapped_column(Date, nullable=False)


class RetentionRule(Base, MasterMixin):
    __tablename__ = "retention_rules"
    __table_args__ = (UniqueConstraint("tenant_id", "category", name="uq_retention_rules_category"),)

    category: Mapped[str] = mapped_column(String(255), nullable=False)
    days: Mapped[int] = mapped_column(Integer, nullable=False)
