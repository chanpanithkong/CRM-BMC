"""Quote arithmetic, revisions and expiry (BR-QTE-01, BR-QTE-02, SRS rounding rules)."""
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.exceptions import conflict, field_error
from app.models.access import Branch
from app.models.base import utc_now
from app.models.governance import TaxCode
from app.models.quotes import Acceptance, Quote, QuoteLine
from app.models.sales import Opportunity
from app.services import audit
from app.services.numbering import local_today

SCALE = {"USD": Decimal("0.01"), "KHR": Decimal("1")}
HUNDRED = Decimal(100)


def to_scale(amount: Decimal, currency: str) -> Decimal:
    return amount.quantize(SCALE[currency], ROUND_HALF_UP)


def amounts(lines: Iterable[tuple[int, Decimal]], discount_pct: Decimal, tax_pct: Decimal, currency: str) -> dict[str, Decimal]:
    """Discount the subtotal, round net, then round tax on that net. The total is their sum."""
    subtotal = sum((q * Decimal(p) for q, p in lines), Decimal(0))
    net = to_scale(subtotal * (HUNDRED - discount_pct) / HUNDRED, currency)
    tax = to_scale(net * tax_pct / HUNDRED, currency)
    return {"subtotal": subtotal, "net": net, "tax": tax, "total": net + tax}


def effective_discount(lines: Iterable[tuple[int, Decimal, Decimal]], discount_pct: Decimal) -> Decimal:
    """The discount against the price list. A line priced under the list counts; one priced over it does not hide another."""
    listed = charged = Decimal(0)
    for quantity, price, list_price in lines:
        listed += quantity * Decimal(list_price)
        charged += quantity * min(Decimal(price), Decimal(list_price))
    if not listed:
        return Decimal(discount_pct)
    return (HUNDRED - charged * (HUNDRED - discount_pct) / listed).quantize(Decimal("0.0001"), ROUND_HALF_UP)


async def tax_percent(db: AsyncSession, label: str) -> Decimal:
    stmt = select(TaxCode.percent).where(TaxCode.label == label, TaxCode.effective <= local_today()).order_by(TaxCode.effective.desc()).limit(1)
    percent = (await db.execute(stmt)).scalar_one_or_none()
    if percent is None:
        raise field_error("tax_label", "Choose a tax code that is in effect today", "INVALID_REFERENCE")
    return Decimal(percent)


async def tax_choices(db: AsyncSession) -> list[tuple[str, Decimal]]:
    stmt = select(TaxCode).where(TaxCode.effective <= local_today()).order_by(TaxCode.effective)
    return sorted({t.label: Decimal(t.percent) for t in (await db.execute(stmt)).scalars()}.items())


async def lines_of(db: AsyncSession, quote_id: uuid.UUID) -> list[QuoteLine]:
    stmt = select(QuoteLine).where(QuoteLine.parent_id == quote_id).order_by(QuoteLine.line_no)
    return list((await db.execute(stmt)).scalars())


async def reprice(db: AsyncSession, quote: Quote) -> bool:
    """Set the totals from the saved lines and the tax in effect today. True when any figure moved."""
    lines = await lines_of(db, quote.id)
    tax_pct = await tax_percent(db, quote.tax_label)
    figures = {
        "tax_pct": tax_pct, **amounts([(x.quantity, x.unit_price) for x in lines], Decimal(quote.discount_pct), tax_pct, quote.currency_code or "USD"),
        "effective_discount_pct": effective_discount([(x.quantity, x.unit_price, x.list_price) for x in lines], Decimal(quote.discount_pct)),
    }
    moved = [k for k, v in figures.items() if getattr(quote, k) is None or Decimal(getattr(quote, k)) != v]
    for k in moved:
        setattr(quote, k, figures[k])
    return bool(moved)


def limit_of() -> Any:
    """The discount limit of the quote's branch, as a correlated column."""
    return select(Branch.discount_limit_pct).where(Branch.id == Quote.branch_id).correlate(Quote).scalar_subquery()


def is_current() -> Any:
    """Quotes that can still move: the deal is open and no newer revision was issued."""
    newer = aliased(Quote)
    replaced = select(newer.id).where(newer.opportunity_id == Quote.opportunity_id, newer.revision > Quote.revision, newer.submitted_at.is_not(None))
    deal = select(Opportunity.id).where(Opportunity.id == Quote.opportunity_id, Opportunity.status == "OPEN")
    return deal.correlate(Quote).exists() & ~replaced.correlate(Quote).exists()


async def discount_limit(db: AsyncSession, branch_id: uuid.UUID) -> Decimal:
    return Decimal((await db.execute(select(Branch.discount_limit_pct).where(Branch.id == branch_id))).scalar_one())


async def current_revision(db: AsyncSession, opportunity_id: uuid.UUID) -> Optional[Quote]:
    """The newest revision ever issued for the deal. A draft does not replace what the customer holds."""
    stmt = select(Quote).where(Quote.opportunity_id == opportunity_id, Quote.submitted_at.is_not(None)).order_by(Quote.revision.desc()).limit(1)
    return (await db.execute(stmt)).scalar_one_or_none()


async def require_acceptable(db: AsyncSession, quote: Quote) -> None:
    if quote.status == "EXPIRED" or (quote.status == "ISSUED" and quote.expires < local_today()):
        raise conflict("QUOTE_EXPIRED", "This quote has expired. Issue a new revision.")
    if quote.status != "ISSUED":
        raise conflict("INVALID_STATE", "Only an issued quote can be accepted")
    current = await current_revision(db, quote.opportunity_id)
    if current is None or current.id != quote.id:
        raise conflict("STALE_REVISION", "A newer revision was issued. Only that one can be accepted.")


async def accept(db: AsyncSession, actor: Any, quote: Quote, signer: str, evidence_ref: str) -> None:
    """FR-064, FR-072: the customer's signature against exactly this revision. Caller holds the deal and quote locks, and commits."""
    await require_acceptable(db, quote)
    db.add(Acceptance(quote_id=quote.id, signer=signer, evidence_ref=evidence_ref, branch_id=quote.branch_id))
    quote.status, quote.completed_at, quote.completed_by = "ACCEPTED", utc_now(), actor.id
    await db.flush()
    await audit.record(db, actor, "accept", "quotes", quote.id, {"status": "ISSUED"}, {"status": "ACCEPTED", "revision": quote.revision, "evidence_ref": evidence_ref})


async def last_revision(db: AsyncSession, opportunity_id: uuid.UUID) -> int:
    return (await db.execute(select(func.max(Quote.revision)).where(Quote.opportunity_id == opportunity_id))).scalar_one() or 0


async def expire(db: AsyncSession) -> int:
    """Daily job: issued quotes past their last day. Acceptance is refused from that day on even before this runs."""
    stmt = (
        update(Quote).where(Quote.status == "ISSUED", Quote.expires < local_today())
        .values(status="EXPIRED", updated_at=utc_now(), row_version=Quote.row_version + 1)
    )
    return int((await db.execute(stmt, execution_options={"synchronize_session": False})).rowcount)  # type: ignore[attr-defined]
