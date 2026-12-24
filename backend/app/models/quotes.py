"""M06 Quotations."""
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import CheckConstraint, Date, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import DocMixin, JSONType, LedgerMixin, MasterMixin, UTCDateTime, fk
from app.models.sales import _doc


class Product(Base, MasterMixin):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("tenant_id", "sku", name="uq_products_sku"), CheckConstraint("unit_price >= 0", name="ck_products_price"))

    sku: Mapped[str] = mapped_column(String(255), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(255), nullable=False)


class Quote(Base, DocMixin):
    """One revision of the offer for a deal. Its terms never change once issued."""

    __tablename__ = "quotes"
    __table_args__ = (
        *_doc("quotes", "DRAFT", "APPROVED", "ISSUED", "ACCEPTED", "EXPIRED", "DECLINED"),
        UniqueConstraint("tenant_id", "opportunity_id", "revision", name="uq_quotes_revision"),
        CheckConstraint("discount_pct BETWEEN 0 AND 100", name="ck_quotes_discount"),
    )

    opportunity_id: Mapped[uuid.UUID] = fk("opportunities.id", nullable=False)
    account_id: Mapped[uuid.UUID] = fk("accounts.id", nullable=False)  # the customer the offer was made to (BR-OPP-02)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    expires: Mapped[date] = mapped_column(Date, nullable=False)
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    tax_label: Mapped[str] = mapped_column(String(255), nullable=False)
    tax_pct: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal(0), nullable=False)
    net: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal(0), nullable=False)
    tax: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal(0), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal(0), nullable=False)
    # Discount including lines priced under the price list; this is what the approval limit applies to.
    effective_discount_pct: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal(0), nullable=False)
    # Everyone who set commercial terms. None of them may approve (section 16.5).
    authors: Mapped[list[Any]] = mapped_column(JSONType, default=list, nullable=False)


class QuoteLine(Base, MasterMixin):
    __tablename__ = "quote_lines"
    __table_args__ = (
        UniqueConstraint("parent_id", "line_no", name="uq_quote_lines_line_no"),
        CheckConstraint("quantity > 0", name="ck_quote_lines_quantity"),
        CheckConstraint("unit_price >= 0", name="ck_quote_lines_price"),
    )

    parent_id: Mapped[uuid.UUID] = fk("quotes.id", nullable=False, ondelete="CASCADE")
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    product_id: Mapped[uuid.UUID] = fk("products.id", nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)  # as offered; later product edits do not reach it
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    list_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)


class Approval(Base, LedgerMixin):
    __tablename__ = "approvals"
    __table_args__ = (CheckConstraint("decision IN ('APPROVED', 'REJECTED')", name="ck_approvals_decision"),)

    quote_id: Mapped[uuid.UUID] = fk("quotes.id", nullable=False)
    reviewer_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    decision: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # The terms this decision was about.
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)


class Acceptance(Base, LedgerMixin):
    __tablename__ = "acceptances"
    __table_args__ = (UniqueConstraint("tenant_id", "quote_id", name="uq_acceptances_quote"),)

    quote_id: Mapped[uuid.UUID] = fk("quotes.id", nullable=False)
    signer: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(255), nullable=False)


class QuoteLink(Base, MasterMixin):
    """The customer's private link to one issued quote (SEC-30). Only a hash of its token is kept."""

    __tablename__ = "quote_links"

    quote_id: Mapped[uuid.UUID] = fk("quotes.id", nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    viewed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)  # first opened


class ExternalInvoice(Base, MasterMixin):
    """What the billing system reported (Appendix F). Matched against the accepted revision; a mismatch waits for review."""

    __tablename__ = "external_invoices"
    __table_args__ = (
        UniqueConstraint("tenant_id", "connector_id", "external_id", name="uq_external_invoices_id"),
        CheckConstraint("status IN ('MATCHED', 'QUARANTINED', 'RESOLVED')", name="ck_external_invoices_status"),
    )

    connector_id: Mapped[uuid.UUID] = fk("connectors.id", nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    reference: Mapped[str] = mapped_column(String(255), nullable=False)  # the event key we sent, as billing repeated it
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    problems: Mapped[list[Any]] = mapped_column(JSONType, default=list, nullable=False)
    quote_id: Mapped[Optional[uuid.UUID]] = fk("quotes.id", nullable=True)
    opportunity_id: Mapped[Optional[uuid.UUID]] = fk("opportunities.id", nullable=True)
    branch_id: Mapped[Optional[uuid.UUID]] = fk("branches.id", nullable=True)
    resolution: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    resolved_by: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
