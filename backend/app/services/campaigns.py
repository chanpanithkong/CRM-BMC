"""Audiences, message text and dispatch (BR-MKT-01, BR-MKT-02)."""
import base64
import hashlib
import hmac
import re
import uuid
from datetime import timedelta
from typing import Any, Optional

from sqlalchemy import func, select, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.tenancy import current_tenant
from app.models.access import Tenant
from app.models.accounts import Account, Channel, Contact
from app.models.base import utc_now
from app.models.campaigns import ATTEMPTED, Campaign, Recipient, Response
from app.models.sales import Opportunity
from app.services import audit, consent, messaging
from app.services.contacts import promotable_channels

PURPOSE = "MARKETING"
VARIABLES = ("full_name", "account_name", "sender_name")
TOKEN = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
LATE = timedelta(hours=24)  # a campaign missed by more than this waits for a person to launch it
PER_PASS = 2000
BULK = {"synchronize_session": False}

FOOTER = {
    "en": "{sender}\nTo stop these messages: {link}",
    "km": "{sender}\nដើម្បីឈប់ទទួលសារទាំងនេះ៖ {link}",
}


# ------------------------------------------------------------------ audience
def _deal(value: str) -> Any:
    return select(Opportunity.contact_id).where(Opportunity.status == value)


FIELDS: dict[str, Any] = {
    "province": lambda v: Contact.account_id.in_(select(Account.id).where(func.lower(Account.province) == v.lower())),
    "account_id": lambda v: Contact.account_id == uuid.UUID(v),
    "preferred_language": lambda v: Contact.preferred_language == v,
    "medium": lambda v: Channel.medium == v,
    "deal_status": lambda v: Contact.id.in_(_deal(v)),
}


def _condition(rule: dict[str, Any]) -> Any:
    make, value = FIELDS[rule["field"]], rule["value"]
    if rule["op"] == "in":
        first, *rest = [make(v) for v in value]
        for x in rest:
            first = first | x
        return first
    return ~make(value) if rule["op"] == "ne" else make(value)


def _matching(stmt: Any, filter_json: dict[str, Any]) -> Any:
    return stmt.where(*(_condition(r) for r in filter_json["rules"]))


def _bounced() -> Any:
    """The address was refused for good since the channel was last corrected."""
    return select(Recipient.id).where(
        Recipient.address_hash == Channel.address_hash, Recipient.delivery_state == "BOUNCED", Recipient.sent_at > Channel.updated_at
    ).correlate(Channel).exists()


async def audience(db: AsyncSession, filter_json: dict[str, Any]) -> tuple[dict[str, int], list[tuple[uuid.UUID, str]]]:
    """One channel per address, permitted at this moment, with what was left out and why."""
    key = Channel.address_hash
    everyone = _matching(promotable_channels().where(Channel.redacted_at.is_(None)), filter_json).with_only_columns(func.count(Channel.id), func.count(key.distinct()))
    matched, distinct = (await db.execute(everyone)).one()
    stmt = _matching(consent.sendable(PURPOSE), filter_json).where(~_bounced()).with_only_columns(Channel.id, key).order_by(Channel.created_at, Channel.id)
    chosen: dict[str, uuid.UUID] = {}
    for channel_id, address_hash in (await db.execute(stmt)).all():
        chosen.setdefault(address_hash, channel_id)
    counts = {"matched": matched, "duplicates": matched - distinct, "without_permission": distinct - len(chosen), "recipients": len(chosen)}
    return counts, [(c, h) for h, c in chosen.items()]


async def still_allowed(db: AsyncSession, row: Recipient) -> Optional[str]:
    """BR-MKT-01, FR-080: asked again for every message, just before it goes. Returns the reason to hold it back."""
    if not await consent.allowed(db, PURPOSE, [row.channel_id]):
        return "NO_PERMISSION"
    ok = select(Channel.id).where(Channel.id == row.channel_id, Channel.address_hash == row.address_hash, ~_bounced())
    return None if (await db.execute(ok)).scalar_one_or_none() else "ADDRESS_NOT_USABLE"


# ------------------------------------------------------------------ text
def unresolved(*texts: str) -> list[str]:
    """FR-092: placeholders that no recipient could fill, and braces that do not form one."""
    bad = []
    for text in texts:
        bad += [name or "{{}}" for name in TOKEN.findall(text) if name not in VARIABLES]
        if re.search(r"\{\{|\}\}", TOKEN.sub("", text)):
            bad.append("{{")
    return sorted(set(bad))


def render(text: str, values: dict[str, str]) -> str:
    return TOKEN.sub(lambda m: values[m[1]], text)


def _sign(raw: bytes) -> bytes:
    key = hashlib.sha256(f"stop-link:{get_settings().DATA_ENCRYPTION_KEY}".encode()).digest()
    return hmac.new(key, raw, hashlib.sha256).digest()[:16]


def stop_token(tenant_id: uuid.UUID, channel_id: uuid.UUID) -> str:
    raw = tenant_id.bytes + channel_id.bytes
    return base64.urlsafe_b64encode(raw + _sign(raw)).decode()


def read_stop_token(token: str) -> Optional[tuple[uuid.UUID, uuid.UUID]]:
    try:
        raw = base64.b64decode(token, altchars=b"-_", validate=True)
    except ValueError:
        return None
    if len(raw) != 48 or not hmac.compare_digest(_sign(raw[:32]), raw[32:]):
        return None
    return uuid.UUID(bytes=raw[:16]), uuid.UUID(bytes=raw[16:32])


async def compose(db: AsyncSession, campaign: Campaign, channel: Channel) -> messaging.Message:
    """Appendix K: every promotion names its sender and carries a link to stop. The link has no readable personal data."""
    who = (await db.execute(select(Contact.full_name, Account.legal_name).join(Account, Account.id == Contact.account_id).where(Contact.id == channel.contact_id))).one()
    tenant = (await db.execute(select(Tenant).where(Tenant.id == channel.tenant_id))).scalar_one()
    values = {"full_name": who[0], "account_name": who[1], "sender_name": tenant.display_name}
    # After "#", so the token stays out of server logs.
    link = f"{get_settings().PUBLIC_URL.rstrip('/')}/unsubscribe#{stop_token(tenant.id, channel.id)}"
    footer = FOOTER[campaign.locale or "en"].format(sender=tenant.display_name, link=link)
    return messaging.Message(channel.medium, channel.address, messaging.one_line(render(campaign.subject or "", values)), f"{render(campaign.body or '', values)}\n\n{footer}")


# ------------------------------------------------------------------ dispatch
def is_due(campaign: Campaign) -> bool:
    return campaign.launch_at <= utc_now()


async def start(db: AsyncSession, campaign: Campaign, actor: Any) -> None:
    """Caller holds the row lock and has checked status and time."""
    campaign.status, campaign.approved_at, campaign.approved_by = "RUNNING", utc_now(), actor.id
    await db.flush()
    await audit.record(db, actor, "launch", "campaigns", campaign.id, {"status": "SCHEDULED"}, {"status": "RUNNING"})


async def _locked(db: AsyncSession, campaign_id: uuid.UUID, status: str) -> Optional[Campaign]:
    stmt = select(Campaign).where(Campaign.id == campaign_id, Campaign.status == status).with_for_update().execution_options(populate_existing=True)
    return (await db.execute(stmt)).scalar_one_or_none()


async def work(db: AsyncSession) -> int:
    """Start what is due, send what is waiting, close what is finished. FR-088: nothing goes before the set time."""
    if messaging.transport() is None:
        return 0
    await messaging.give_up_uncertain(db, Recipient)
    now = utc_now()
    due = select(Campaign.id).where(Campaign.status == "SCHEDULED", Campaign.launch_at <= now, Campaign.launch_at > now - LATE)
    for campaign_id in (await db.execute(due)).scalars().all():
        campaign = await _locked(db, campaign_id, "SCHEDULED")
        if campaign and is_due(campaign):
            await start(db, campaign, audit.system(db, campaign.branch_id))
        await db.commit()
    sent = 0
    for campaign_id in (await db.execute(select(Campaign.id).where(Campaign.status == "RUNNING"))).scalars().all():
        sent += await dispatch(db, campaign_id)
    return sent


async def dispatch(db: AsyncSession, campaign_id: uuid.UUID, limit: int = PER_PASS) -> int:
    waiting = select(Recipient.id).where(Recipient.campaign_id == campaign_id, Recipient.delivery_state == "PENDING").order_by(Recipient.id).limit(limit)
    sent = 0

    async def prepare(row: Recipient) -> Any:
        campaign = (await db.execute(select(Campaign).where(Campaign.id == row.campaign_id).execution_options(populate_existing=True))).scalar_one()
        if campaign.status != "RUNNING" or not is_due(campaign):
            return "STOPPED"
        reason = await still_allowed(db, row)
        if reason:
            return reason
        channel = (await db.execute(select(Channel).where(Channel.id == row.channel_id).execution_options(populate_existing=True))).scalar_one()
        return await compose(db, campaign, channel)

    for recipient_id in (await db.execute(waiting)).scalars().all():
        try:
            result = await messaging.deliver(db, Recipient, recipient_id, prepare)
        except messaging.Unavailable:
            return sent  # the next pass tries again
        if result:
            sent += 1
            if result.delivered:
                await record_response(db, recipient_id, f"{result.ref}:DELIVERED", "DELIVERED")
                await db.commit()
    campaign = await _locked(db, campaign_id, "RUNNING")
    left = select(func.count(Recipient.id)).where(Recipient.campaign_id == campaign_id, Recipient.delivery_state.in_(("PENDING", "SENDING")))
    if campaign and not (await db.execute(left)).scalar_one():
        await complete(db, campaign, audit.system(db, campaign.branch_id))
    await db.commit()
    return sent


async def complete(db: AsyncSession, campaign: Campaign, actor: Any) -> None:
    """Whatever has not been sent stays unsent."""
    stop = update(Recipient).where(Recipient.campaign_id == campaign.id, Recipient.delivery_state == "PENDING").values(
        delivery_state="STOPPED", updated_at=utc_now(), row_version=Recipient.row_version + 1)
    stopped = (await db.execute(stop, execution_options=BULK)).rowcount  # type: ignore[attr-defined]
    campaign.status, campaign.completed_at, campaign.completed_by = "COMPLETED", utc_now(), actor.id
    await db.flush()
    await audit.record(db, actor, "finish", "campaigns", campaign.id, {"status": "RUNNING"}, {"status": "COMPLETED", "not_sent": stopped})


async def record_response(db: AsyncSession, recipient_id: uuid.UUID, event_key: str, outcome: str) -> bool:
    """FR-096: False, and nothing changes, when this event was already recorded. Caller commits."""
    stmt = select(Recipient).where(Recipient.id == recipient_id).with_for_update().execution_options(populate_existing=True)
    row = (await db.execute(stmt)).scalar_one()
    insert = (postgresql if db.get_bind().dialect.name == "postgresql" else sqlite).insert(Response)
    added = insert.values(
        id=uuid.uuid4(), tenant_id=current_tenant(db), recipient_id=recipient_id, event_key=event_key, outcome=outcome, created_at=utc_now()
    ).on_conflict_do_nothing(index_elements=["tenant_id", "event_key"])
    if (await db.execute(added.returning(Response.id))).scalar_one_or_none() is None:
        return False
    if outcome == "BOUNCED":
        row.delivery_state = "BOUNCED"
    elif row.delivery_state in ("SENT", "SENDING", "FAILED"):  # opening it proves it arrived
        row.delivery_state = "DELIVERED"
    await db.flush()
    return True


async def counts(db: AsyncSession, campaign_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, int]]:
    """FR-094: attempted and delivered are counted apart."""
    stmt = select(Recipient.campaign_id, Recipient.delivery_state, func.count(Recipient.id)).where(Recipient.campaign_id.in_(campaign_ids)).group_by(Recipient.campaign_id, Recipient.delivery_state)
    out = {c: {"planned": 0, "waiting": 0, "attempted": 0, "delivered": 0, "bounced": 0, "held_back": 0} for c in campaign_ids}
    for campaign_id, state, n in (await db.execute(stmt)).all():
        t = out[campaign_id]
        t["planned"] += n
        for name, states in (("waiting", ("PENDING", "SENDING")), ("attempted", ATTEMPTED), ("delivered", ("DELIVERED",)), ("bounced", ("BOUNCED",)), ("held_back", ("SUPPRESSED", "STOPPED"))):
            t[name] += n if state in states else 0
    return out
