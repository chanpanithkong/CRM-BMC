"""Who may be contacted, and for what (BR-CNS-01). Every sender asks here at the moment of sending."""
import uuid
from typing import Any, Iterable

from sqlalchemy import Select, and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.accounts import Channel
from app.models.base import utc_now
from app.models.privacy import Preference, Proof, Withdrawal
from app.services.contacts import promotable_channels

PURPOSES = ("MARKETING", "SURVEY", "SERVICE")
# A reply the customer asked for needs no recorded permission; everything else is suppressed until one exists (FR-076).
WITHOUT_CONSENT = ("SERVICE",)


def sendable(purpose: str) -> Select[Any]:
    """Channels that may receive this purpose now: verified, permitted with evidence, and not withdrawn since."""
    if purpose not in PURPOSES:
        raise ValueError(f"Unknown purpose {purpose}")
    now = utc_now()
    other, twin = aliased(Preference), aliased(Channel)
    # The same address may sit on two contacts. The latest refusal of either one counts.
    refused = exists(
        select(other.id).join(twin, twin.id == other.channel_id).where(
            twin.address_hash == Channel.address_hash, other.purpose == purpose, other.decision != "GRANTED",
            or_(Preference.id.is_(None), other.effective >= Preference.effective),
        ).correlate(Channel, Preference)
    )
    last_withdrawal = select(func.max(Withdrawal.received)).where(Withdrawal.preference_id == Preference.id).correlate(Preference).scalar_subquery()
    withdrawn = exists(select(Withdrawal.id).where(Withdrawal.preference_id == Preference.id, Withdrawal.received >= Preference.effective).correlate(Preference))
    # Evidence belongs to one preference, so an email proof says nothing about SMS (FR-078), and an old one does not renew consent.
    proven = exists(
        select(Proof.id).where(Proof.preference_id == Preference.id, or_(last_withdrawal.is_(None), Proof.captured > last_withdrawal)).correlate(Preference)
    )
    granted = and_(Preference.decision == "GRANTED", Preference.effective <= now, ~withdrawn)
    allowed = or_(Preference.id.is_(None), granted) if purpose in WITHOUT_CONSENT else and_(granted, proven)
    out: Select[Any] = (
        promotable_channels().outerjoin(Preference, and_(Preference.channel_id == Channel.id, Preference.purpose == purpose))
        .where(Channel.redacted_at.is_(None), ~refused, allowed)
    )
    return out


async def allowed(db: AsyncSession, purpose: str, channel_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    """The channels of a queue that may still be sent to. Call it just before dispatch, not when queueing (FR-080)."""
    stmt = sendable(purpose).with_only_columns(Channel.id).where(Channel.id.in_(set(channel_ids)))
    return set((await db.execute(stmt)).scalars())
