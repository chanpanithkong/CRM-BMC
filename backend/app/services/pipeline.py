"""Forecast arithmetic and the closing rules of a deal."""
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sales import Opportunity


def weighted(deal: Opportunity) -> Decimal:
    """BR-OPP-01: amount x probability / 100 while open; a closed deal contributes nothing."""
    return share(deal.amount, deal.probability) if deal.status == "OPEN" else Decimal(0)


def share(amount: Decimal, probability: int) -> Decimal:
    return (Decimal(amount) * probability / 100).quantize(Decimal("0.0001"), ROUND_HALF_UP)


async def totals(db: AsyncSession, visible) -> list[dict[str, Any]]:
    """Open deals per currency; currencies are never added together."""
    stmt = (
        select(Opportunity.currency_code, Opportunity.probability, func.count(Opportunity.id), func.sum(Opportunity.amount))
        .where(Opportunity.status == "OPEN", Opportunity.id.in_(visible)).group_by(Opportunity.currency_code, Opportunity.probability)
    )
    out: dict[str, dict[str, Any]] = {}
    for currency, probability, deals, amount in (await db.execute(stmt)).all():
        t = out.setdefault(currency, {"currency_code": currency, "deals": 0, "amount": Decimal(0), "weighted_amount": Decimal(0)})
        t["deals"] += deals
        t["amount"] += Decimal(amount)
        t["weighted_amount"] += share(amount, probability)
    return [out[c] for c in sorted(out, reverse=True)]


async def accepted_quote(db: AsyncSession, deal: Opportunity) -> Optional[uuid.UUID]:
    """BR-OPP-02: the accepted quote of the deal's current revision, for the deal's own account.

    Quotations arrive with M06 (Phase 3). Until then no quote exists, so no deal can be won.
    """
    return None
