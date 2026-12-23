from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import conflict
from app.models.governance import RateCard
from app.services.numbering import local_today


async def current_rate(db: AsyncSession, on: Optional[date] = None) -> Optional[RateCard]:
    stmt = select(RateCard).where(RateCard.effective <= (on or local_today())).order_by(RateCard.effective.desc()).limit(1)
    return (await db.execute(stmt)).scalar_one_or_none()


@dataclass(frozen=True)
class RateSnapshot:
    khr_per_usd: Decimal
    effective: date


async def freeze_rate(db: AsyncSession, on: Optional[date] = None) -> RateSnapshot:
    """FR-140, VR-06: a document copies this value into exchange_rate when issued, so later cards cannot move it."""
    card = await current_rate(db, on)
    if card is None:
        raise conflict("RATE_MISSING", "No exchange rate is effective on this date")
    return RateSnapshot(card.khr_per_usd, card.effective)
