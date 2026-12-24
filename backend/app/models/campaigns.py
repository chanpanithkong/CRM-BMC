"""M08 Campaigns, and the delivery state shared by every outgoing message."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import CheckConstraint, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import DocMixin, JSONType, LedgerMixin, MasterMixin, UTCDateTime, fk
from app.models.sales import _doc

DELIVERY_STATES = ("PENDING", "SENDING", "SENT", "DELIVERED", "BOUNCED", "FAILED", "SUPPRESSED", "STOPPED")
ATTEMPTED = ("SENT", "DELIVERED", "BOUNCED", "FAILED")


class Outgoing:
    """One message to one address. It is claimed before it is sent, so it can never go out twice."""

    delivery_state: Mapped[str] = mapped_column(String(255), default="PENDING", nullable=False)
    claimed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)  # set by every attempt, successful or not
    provider_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    last_error: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


def _states(table: str) -> CheckConstraint:
    return CheckConstraint(f"delivery_state IN ({', '.join(repr(s) for s in DELIVERY_STATES)})", name=f"ck_{table}_state")


class Segment(Base, MasterMixin):
    __tablename__ = "segments"
    __table_args__ = (UniqueConstraint("tenant_id", "label", name="uq_segments_label"),)

    label: Mapped[str] = mapped_column(String(255), nullable=False)
    filter_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)


class Template(Base, MasterMixin):
    __tablename__ = "templates"
    __table_args__ = (CheckConstraint("locale IN ('en', 'km')", name="ck_templates_locale"),)

    locale: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(String(255), nullable=False)


class Campaign(Base, DocMixin):
    __tablename__ = "campaigns"
    __table_args__ = (*_doc("campaigns", "DRAFT", "SCHEDULED", "RUNNING", "COMPLETED"), CheckConstraint("budget >= 0", name="ck_campaigns_budget"))

    segment_id: Mapped[uuid.UUID] = fk("segments.id", nullable=False)
    template_id: Mapped[uuid.UUID] = fk("templates.id", nullable=False)
    launch_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    budget: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    # Copied when scheduled, so later template edits do not reach messages already planned.
    locale: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    subject: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    body: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class Recipient(Base, MasterMixin, Outgoing):
    __tablename__ = "recipients"
    __table_args__ = (
        UniqueConstraint("tenant_id", "campaign_id", "address_hash", name="uq_recipients_destination"),  # BR-MKT-02
        _states("recipients"),
        Index("ix_recipients_queue", "tenant_id", "campaign_id", "delivery_state"),
    )

    campaign_id: Mapped[uuid.UUID] = fk("campaigns.id", nullable=False)
    channel_id: Mapped[uuid.UUID] = fk("channels.id", nullable=False)
    address_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)


class Response(Base, LedgerMixin):
    """What the message service reported. A repeated event_key is ignored (FR-096)."""

    __tablename__ = "responses"
    __table_args__ = (
        UniqueConstraint("tenant_id", "event_key", name="uq_responses_event_key"),
        CheckConstraint("outcome IN ('DELIVERED', 'BOUNCED', 'OPENED', 'CLICKED')", name="ck_responses_outcome"),
    )

    recipient_id: Mapped[uuid.UUID] = fk("recipients.id", nullable=False)
    event_key: Mapped[str] = mapped_column(String(255), nullable=False)
    outcome: Mapped[str] = mapped_column(String(255), nullable=False)
