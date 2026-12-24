"""Forecast arithmetic and the closing rules of a deal."""
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.integration import Connector
from app.models.quotes import Quote
from app.models.sales import Opportunity
from app.services.outbox import enqueue
from app.services.quotes import current_revision


def weighted(deal: Opportunity) -> Decimal:
    """BR-OPP-01: amount x probability / 100 while open; a closed deal contributes nothing."""
    return share(deal.amount, deal.probability) if deal.status == "OPEN" else Decimal(0)


def share(amount: Decimal, probability: int) -> Decimal:
    return (Decimal(amount) * probability / 100).quantize(Decimal("0.0001"), ROUND_HALF_UP)


async def totals(db: AsyncSession, visible: Any) -> list[dict[str, Any]]:
    """Open deals per currency; currencies are never added together."""
    stmt = (
        select(Opportunity.currency_code, Opportunity.probability, func.count(Opportunity.id), func.sum(Opportunity.amount))
        .where(Opportunity.status == "OPEN", Opportunity.id.in_(visible)).group_by(Opportunity.currency_code, Opportunity.probability)
    )
    out: dict[str, dict[str, Any]] = {}
    for currency, probability, deals, amount in (await db.execute(stmt)).all():
        t = out.setdefault(currency, {"currency_code": currency, "deals": 0, "amount": Decimal(0), "weighted_amount": Decimal(0)})  # type: ignore[arg-type]
        t["deals"] += deals
        t["amount"] += Decimal(amount)
        t["weighted_amount"] += share(amount, probability)
    return [out[c] for c in sorted(out, reverse=True)]


async def accepted_quote(db: AsyncSession, deal: Opportunity) -> Optional[Quote]:
    """BR-OPP-02: the deal's newest issued revision, if the customer accepted it and it was made to the deal's account."""
    quote = await current_revision(db, deal.id)
    return quote if quote and quote.status == "ACCEPTED" and quote.account_id == deal.account_id else None


async def hand_off(db: AsyncSession, deal: Opportunity, quote: Quote) -> int:
    """INT-03: tell each billing connector once which revision was won. The reference leads to the amount and currency."""
    targets = (await db.execute(select(Connector.id).where(Connector.purpose == "BILLING"))).scalars().all()
    for connector_id in targets:
        enqueue(db, connector_id, f"deal.won:{deal.id}", f"quotes/{quote.id}/revisions/{quote.revision}/{quote.currency_code}")
    return len(targets)
