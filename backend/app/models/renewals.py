"""M10 Renewals."""
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, Date, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import DocMixin, MasterMixin, UTCDateTime, fk
from app.models.sales import _doc


class Agreement(Base, DocMixin):
    __tablename__ = "agreements"
    __table_args__ = (
        *_doc("agreements", "DRAFT", "ACTIVE", "EXPIRED"), UniqueConstraint("tenant_id", "opportunity_id", name="uq_agreements_opportunity"),
        CheckConstraint("ends >= starts", name="ck_agreements_dates"), CheckConstraint("annual_amount >= 0", name="ck_agreements_amount"),
    )

    opportunity_id: Mapped[uuid.UUID] = fk("opportunities.id", nullable=False)
    starts: Mapped[date] = mapped_column(Date, nullable=False)
    ends: Mapped[date] = mapped_column(Date, nullable=False)
    annual_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)


class AgreementMilestone(Base, MasterMixin):
    __tablename__ = "milestones"

    agreement_id: Mapped[uuid.UUID] = fk("agreements.id", nullable=False)
    label: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    due_on: Mapped[date] = mapped_column(Date, nullable=False)
    owner_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    notified_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class Renewal(Base, MasterMixin):
    """The new deal made for one agreement and expiry date."""

    __tablename__ = "renewals"
    __table_args__ = (
        UniqueConstraint("tenant_id", "agreement_id", "cycle", name="uq_renewals_cycle"),  # BR-REN-01
        UniqueConstraint("tenant_id", "opportunity_id", name="uq_renewals_opportunity"),
    )

    agreement_id: Mapped[uuid.UUID] = fk("agreements.id", nullable=False)
    opportunity_id: Mapped[uuid.UUID] = fk("opportunities.id", nullable=False)
    cycle: Mapped[date] = mapped_column(Date, nullable=False)


class Survey(Base, MasterMixin):
    __tablename__ = "surveys"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="ck_surveys_rating"),)

    agreement_id: Mapped[uuid.UUID] = fk("agreements.id", nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(String(255), nullable=False)


class Handoff(Base, MasterMixin):
    """Onboarding passed to a support agent when the agreement starts."""

    __tablename__ = "handoffs"
    __table_args__ = (UniqueConstraint("tenant_id", "agreement_id", name="uq_handoffs_agreement"),)

    agreement_id: Mapped[uuid.UUID] = fk("agreements.id", nullable=False)
    agent_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    case_id: Mapped[uuid.UUID] = fk("cases.id", nullable=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
