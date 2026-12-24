"""M13 Analytics."""
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import Boolean, CheckConstraint, Date, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, LedgerMixin, MasterMixin, UTCDateTime, fk


class Report(Base, MasterMixin):
    """A saved question. The answer always depends on who asks and on their branch."""

    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("tenant_id", "title", name="uq_reports_title"),)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    metric: Mapped[str] = mapped_column(String(255), nullable=False)
    filters: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)


class Subscription(Base, MasterMixin):
    __tablename__ = "subscriptions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "report_id", "user_id", "branch_id", name="uq_subscriptions_user"),
        CheckConstraint("cadence IN ('DAILY', 'WEEKLY', 'MONTHLY')", name="ck_subscriptions_cadence"),
    )

    branch_id: Mapped[uuid.UUID] = fk("branches.id", nullable=False)
    report_id: Mapped[uuid.UUID] = fk("reports.id", nullable=False)
    user_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    cadence: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_sent_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class Snapshot(Base, LedgerMixin):
    """A frozen answer with the filters, rate and cutoff that produced it (BR-RPT-02)."""

    __tablename__ = "snapshots"

    report_id: Mapped[uuid.UUID] = fk("reports.id", nullable=False)
    as_of: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    totals: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)


class SalesTarget(Base, MasterMixin):
    __tablename__ = "targets_sales"
    __table_args__ = (
        UniqueConstraint("tenant_id", "owner_id", "currency", "period", name="uq_targets_sales_month"),  # FR-154
        CheckConstraint("quota > 0", name="ck_targets_sales_quota"),
    )

    branch_id: Mapped[uuid.UUID] = fk("branches.id", nullable=False)
    owner_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    period: Mapped[date] = mapped_column(Date, nullable=False)  # the first day of the month
    quota: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(255), nullable=False)


class Attribution(Base, MasterMixin):
    __tablename__ = "attributions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "opportunity_id", "campaign_id", name="uq_attributions_campaign"),
        CheckConstraint("weight BETWEEN 1 AND 100", name="ck_attributions_weight"),
    )

    opportunity_id: Mapped[uuid.UUID] = fk("opportunities.id", nullable=False)
    campaign_id: Mapped[uuid.UUID] = fk("campaigns.id", nullable=False)
    weight: Mapped[int] = mapped_column(Integer, nullable=False)
