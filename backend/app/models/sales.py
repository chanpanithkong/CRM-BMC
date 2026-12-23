"""M03 Leads, M04 Pipeline and M05 Activities."""
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, Date, Index, Integer, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedString
from app.core.database import Base
from app.models.base import DocMixin, LedgerMixin, MasterMixin, UTCDateTime, fk


def _doc(table: str, *states: str):
    """Document tables: unique number per workspace, the states of Appendix H, and the standard list index."""
    allowed = ", ".join(f"'{s}'" for s in states)
    return (
        UniqueConstraint("tenant_id", "doc_no", name=f"uq_{table}_doc_no"),
        CheckConstraint(f"status IN ({allowed})", name=f"ck_{table}_status"),
        Index(f"ix_{table}_list", "tenant_id", "branch_id", "status", "doc_date"),
    )


# ------------------------------------------------------------------ M03 Leads
class Source(Base, MasterMixin):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("tenant_id", "source_code", name="uq_sources_code"),)

    source_code: Mapped[str] = mapped_column(String(255), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RoutingRule(Base, MasterMixin):
    __tablename__ = "routing_rules"
    __table_args__ = (UniqueConstraint("tenant_id", "source_id", "priority", name="uq_routing_rules_priority"),)

    source_id: Mapped[uuid.UUID] = fk("sources.id", nullable=False)
    branch_id: Mapped[uuid.UUID] = fk("branches.id", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)


class Lead(Base, DocMixin):
    __tablename__ = "leads"
    __table_args__ = _doc("leads", "NEW", "QUALIFIED", "CONVERTED", "DISQUALIFIED")

    source_id: Mapped[uuid.UUID] = fk("sources.id", nullable=False)
    owner_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    prospect_name: Mapped[str] = mapped_column(String(255), nullable=False)
    channel_address: Mapped[str] = mapped_column(EncryptedString, nullable=False)  # normalized once a medium is recognised
    original_input: Mapped[str] = mapped_column(EncryptedString, nullable=False)
    medium: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # null: not reachable as entered
    address_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False)


class Qualification(Base, MasterMixin):
    __tablename__ = "qualifications"
    __table_args__ = (
        UniqueConstraint("tenant_id", "lead_id", name="uq_qualifications_lead"),
        CheckConstraint("budget >= 0", name="ck_qualifications_budget"),
    )

    lead_id: Mapped[uuid.UUID] = fk("leads.id", nullable=False)
    need: Mapped[str] = mapped_column(String(255), nullable=False)
    budget: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(255), nullable=False)


class Conversion(Base, LedgerMixin):
    __tablename__ = "conversions"
    __table_args__ = (UniqueConstraint("tenant_id", "lead_id", name="uq_conversions_lead"),)  # BR-LEA-01: one per lead

    lead_id: Mapped[uuid.UUID] = fk("leads.id", nullable=False)
    opportunity_id: Mapped[uuid.UUID] = fk("opportunities.id", nullable=False)
    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)


# ------------------------------------------------------------------ M04 Pipeline
class Stage(Base, MasterMixin):
    __tablename__ = "stages"
    __table_args__ = (
        UniqueConstraint("tenant_id", "label", name="uq_stages_label"),
        CheckConstraint("default_pct BETWEEN 0 AND 100", name="ck_stages_default_pct"),
    )

    label: Mapped[str] = mapped_column(String(255), nullable=False)
    default_pct: Mapped[int] = mapped_column(Integer, nullable=False)


class Opportunity(Base, DocMixin):
    __tablename__ = "opportunities"
    __table_args__ = (
        *_doc("opportunities", "OPEN", "WON", "LOST"),
        CheckConstraint("probability BETWEEN 0 AND 100", name="ck_opportunities_probability"),
        CheckConstraint("amount >= 0", name="ck_opportunities_amount"),
    )

    account_id: Mapped[uuid.UUID] = fk("accounts.id", nullable=False)
    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    owner_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    stage_id: Mapped[uuid.UUID] = fk("stages.id", nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    probability: Mapped[int] = mapped_column(Integer, nullable=False)
    close_date: Mapped[date] = mapped_column(Date, nullable=False)
    source_id: Mapped[Optional[uuid.UUID]] = fk("sources.id", nullable=True)  # copied from the lead (FR-028)


class StageEvent(Base, LedgerMixin):
    __tablename__ = "stage_events"

    opportunity_id: Mapped[uuid.UUID] = fk("opportunities.id", nullable=False)
    stage_id: Mapped[uuid.UUID] = fk("stages.id", nullable=False)
    entered: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Loss(Base, MasterMixin):
    __tablename__ = "losses"
    __table_args__ = (UniqueConstraint("tenant_id", "opportunity_id", name="uq_losses_opportunity"),)

    opportunity_id: Mapped[uuid.UUID] = fk("opportunities.id", nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    competitor: Mapped[str] = mapped_column(String(255), nullable=False)


class Stakeholder(Base, MasterMixin):
    __tablename__ = "stakeholders"
    __table_args__ = (UniqueConstraint("tenant_id", "opportunity_id", "contact_id", "influence", name="uq_stakeholders_role"),)

    opportunity_id: Mapped[uuid.UUID] = fk("opportunities.id", nullable=False)
    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    influence: Mapped[str] = mapped_column(String(255), nullable=False)


# ------------------------------------------------------------------ M05 Activities (calls live in accounts.py)
class Task(Base, DocMixin):
    __tablename__ = "tasks"
    __table_args__ = (*_doc("tasks", "OPEN", "COMPLETED"), Index("ix_tasks_queue", "tenant_id", "owner_id", "status", "due"))

    owner_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    due: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Meeting(Base, MasterMixin):
    __tablename__ = "meetings"
    __table_args__ = (CheckConstraint("ends > starts", name="ck_meetings_interval"),)

    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    starts: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    ends: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


LIVE = text("state <> 'CANCELLED'")


class Reminder(Base, MasterMixin):
    __tablename__ = "reminders"
    __table_args__ = (
        CheckConstraint("state IN ('PENDING', 'SENT', 'CANCELLED')", name="ck_reminders_state"),
        # FR-058: one live reminder per task, time and recipient.
        Index("uq_reminders_live", "tenant_id", "task_id", "fire_at", "recipient_id", unique=True, postgresql_where=LIVE, sqlite_where=LIVE),
        Index("ix_reminders_due", "tenant_id", "state", "fire_at"),
    )

    task_id: Mapped[uuid.UUID] = fk("tasks.id", nullable=False)
    fire_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    recipient_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    state: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class Note(Base, MasterMixin):
    __tablename__ = "notes"
    __table_args__ = (CheckConstraint("visibility IN ('INTERNAL', 'EXTERNAL')", name="ck_notes_visibility"),)

    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    body: Mapped[str] = mapped_column(String(255), nullable=False)
    visibility: Mapped[str] = mapped_column(String(255), nullable=False)
