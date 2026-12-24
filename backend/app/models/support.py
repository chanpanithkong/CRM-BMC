"""M09 Support."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedString
from app.core.database import Base
from app.models.base import DocMixin, LedgerMixin, MasterMixin, UTCDateTime, fk
from app.models.campaigns import Outgoing, _states
from app.models.sales import _doc

PRIORITIES = "('LOW', 'NORMAL', 'HIGH', 'URGENT')"


class Queue(Base, MasterMixin):
    __tablename__ = "queues"
    __table_args__ = (UniqueConstraint("tenant_id", "branch_id", "label", name="uq_queues_label"),)

    branch_id: Mapped[uuid.UUID] = fk("branches.id", nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    owner_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)


class Target(Base, MasterMixin):
    __tablename__ = "targets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "queue_id", "priority", name="uq_targets_priority"),
        CheckConstraint("minutes > 0", name="ck_targets_minutes"),
        CheckConstraint(f"priority IN {PRIORITIES}", name="ck_targets_priority"),
    )

    queue_id: Mapped[uuid.UUID] = fk("queues.id", nullable=False)
    priority: Mapped[str] = mapped_column(String(255), nullable=False)
    minutes: Mapped[int] = mapped_column(Integer, nullable=False)


class Case(Base, DocMixin):
    __tablename__ = "cases"
    __table_args__ = (
        *_doc("cases", "OPEN", "RESOLVED", "CLOSED"), CheckConstraint(f"priority IN {PRIORITIES}", name="ck_cases_priority"),
        Index("ix_cases_due", "tenant_id", "status", "due_at"),
    )

    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    queue_id: Mapped[uuid.UUID] = fk("queues.id", nullable=False)
    assignee_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)  # null: the queue owner was not available (FR-102)
    priority: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    target_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    first_reply: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    response_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    resolution_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    times_resolved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Replies cannot be changed, so each case has its own key: erasing a person destroys it and with it the text.
    text_key: Mapped[Optional[str]] = mapped_column(EncryptedString, nullable=True)


class Reply(Base, LedgerMixin):
    __tablename__ = "replies"
    __table_args__ = (CheckConstraint("visibility IN ('PUBLIC', 'PRIVATE')", name="ck_replies_visibility"),)

    case_id: Mapped[uuid.UUID] = fk("cases.id", nullable=False)
    author_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)  # encrypted with the key of its case
    visibility: Mapped[str] = mapped_column(String(255), nullable=False)


class Escalation(Base, LedgerMixin):
    __tablename__ = "escalations"
    __table_args__ = (UniqueConstraint("case_id", "level", name="uq_escalations_level"),)

    case_id: Mapped[uuid.UUID] = fk("cases.id", nullable=False)
    due_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)


class CaseMessage(Base, MasterMixin, Outgoing):
    """What goes to the requester: that the case was opened, each public reply, and the resolution."""

    __tablename__ = "case_messages"
    __table_args__ = (UniqueConstraint("tenant_id", "event_key", name="uq_case_messages_event_key"), _states("case_messages"))

    case_id: Mapped[uuid.UUID] = fk("cases.id", nullable=False)
    reply_id: Mapped[Optional[uuid.UUID]] = fk("replies.id", nullable=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # OPENED, REPLY, RESOLVED
    event_key: Mapped[str] = mapped_column(String(255), nullable=False)
