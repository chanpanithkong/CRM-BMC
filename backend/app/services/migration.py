"""Bringing the past of another system along (Appendix L): deals after contacts, agreements after deals, and recorded consent.

Rows point at each other by the source system's own keys. Nothing here is sent anywhere: an imported won deal is not handed to billing.
"""
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Iterable, Optional
from zoneinfo import ZoneInfo

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import blind_index
from app.models.access import Branch
from app.models.accounts import Account, Channel, Contact
from app.models.base import utc_now
from app.models.integration import Import, ImportedRecord
from app.models.privacy import Preference, Proof, Withdrawal
from app.models.renewals import Agreement
from app.models.sales import Loss, Opportunity, Stage, StageEvent
from app.services import addresses
from app.services.consent import PURPOSES
from app.services.crud import Money
from app.services.lookup import eligible_sellers
from app.services.numbering import local_today, next_number

OK = "OK"
CURRENCIES = ("USD", "KHR")
FIELDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "DEALS": (("source_key", "contact_key", "stage", "amount", "currency", "close_date"), ("status", "closed_on", "loss_reason", "competitor", "owner_email", "notes")),
    "AGREEMENTS": (("source_key", "deal_key", "starts", "ends", "annual_amount", "currency"), ("status", "notes")),
    "CONSENT": (("source_key", "contact_key", "medium", "address", "purpose"), ("decision", "effective", "evidence_ref", "country")),
}
_money: TypeAdapter[Decimal] = TypeAdapter(Money)


@dataclass
class Checked:
    row_no: int
    code: str = OK
    values: dict[str, str] = field(default_factory=dict)
    channels: list[tuple[str, str, str, str]] = field(default_factory=list)  # contacts: medium, address, original, hash
    found: dict[str, Any] = field(default_factory=dict)  # other kinds: the values as the record needs them


class _Bad(ValueError):
    """Carries the error code of a row."""


# ------------------------------------------------------------------ control totals
def _sum(amounts: Iterable[tuple[str, Decimal]], rows: int) -> dict[str, str]:
    by: dict[str, Decimal] = defaultdict(Decimal)
    for currency, amount in amounts:
        by[currency] += Decimal(amount)
    return {"rows": str(rows), **{c: number(by[c]) for c in CURRENCIES if c in by}}


def number(value: Decimal) -> str:
    """One spelling per amount, so totals can be compared as text."""
    return f"{value.quantize(Decimal('0.0001')).normalize():f}"


def totals(kind: str, checked: list[Checked]) -> dict[str, str]:
    """What the valid rows of the file add up to."""
    good = [c for c in checked if c.code == OK]
    return _sum(((c.found["currency"], c.found["amount"]) for c in good if "amount" in c.found), len(good))


def differences(imp: Import) -> dict[str, dict[str, Optional[str]]]:
    """Control totals the source system stated and the file does not meet."""
    have = imp.totals or {}
    return {k: {"expected": v, "found": have.get(k, "0")} for k, v in (imp.expected or {}).items() if v != have.get(k, "0")}


async def landed(db: AsyncSession, imp: Import) -> dict[str, str]:
    """The same totals read back from the tables, not from the file."""
    mine = select(ImportedRecord.record_id).where(ImportedRecord.import_id == imp.id)
    rows = (await db.execute(select(func.count()).select_from(mine.subquery()))).scalar_one()
    amounts: list[Any] = []
    if imp.kind == "DEALS":
        amounts = list((await db.execute(select(Opportunity.currency_code, Opportunity.amount).where(Opportunity.id.in_(mine)))).all())
    if imp.kind == "AGREEMENTS":
        amounts = list((await db.execute(select(Agreement.currency_code, Agreement.annual_amount).where(Agreement.id.in_(mine)))).all())
    return _sum(((c, a) for c, a in amounts), rows)


# ------------------------------------------------------------------ reading one value
def _day(v: dict[str, str], name: str) -> date:
    try:
        return date.fromisoformat(v[name])
    except ValueError:
        raise _Bad(f"INVALID_{name.upper()}")


def _amount(v: dict[str, str], name: str) -> dict[str, Any]:
    try:
        amount = _money.validate_python(v[name])
    except ValidationError:
        raise _Bad(f"INVALID_{name.upper()}")
    return {"amount": amount, "currency": _choice(v, "currency", CURRENCIES)}


def _choice(v: dict[str, str], name: str, allowed: tuple[str, ...], default: str = "") -> str:
    value = v[name].upper() or default
    if value not in allowed:
        raise _Bad(f"INVALID_{name.upper()}")
    return value


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time(), ZoneInfo(get_settings().TZ))


# ------------------------------------------------------------------ checking
class _Known:
    """What the rows may point at, read once per file."""

    contacts: dict[str, Contact]
    stages: dict[str, Stage]
    sellers: dict[str, uuid.UUID]
    owners: dict[uuid.UUID, uuid.UUID]
    deals: dict[str, Opportunity]
    agreed: set[uuid.UUID]
    channels: dict[tuple[uuid.UUID, str], uuid.UUID]
    decided: set[tuple[uuid.UUID, str]]


async def _contacts(db: AsyncSession, source: str) -> dict[str, Contact]:
    """By source key. A contact that was merged since leads to the one that is left."""
    everyone = {c.id: c for c in (await db.execute(select(Contact))).scalars()}
    out = {}
    for c in everyone.values():
        if c.external_source != source or c.external_key is None:
            continue
        end = c
        while end.merged_into_id:
            end = everyone[end.merged_into_id]
        if end.redacted_at is None:
            out[c.external_key] = end
    return out


async def _load(db: AsyncSession, imp: Import) -> _Known:
    k = _Known()
    if imp.kind != "AGREEMENTS":
        k.contacts = await _contacts(db, imp.source)
    if imp.kind == "DEALS":
        k.stages = {s.label.lower(): s for s in (await db.execute(select(Stage))).scalars()}
        k.sellers = {u.login_email: u.id for u in (await db.execute(eligible_sellers(imp.branch_id))).scalars()}
        k.owners = {id_: owner for id_, owner in (await db.execute(select(Account.id, Account.owner_id))).all()}
    if imp.kind == "AGREEMENTS":
        stmt = select(ImportedRecord.source_key, Opportunity).join(Opportunity, Opportunity.id == ImportedRecord.record_id)
        k.deals = {key: deal for key, deal in (await db.execute(stmt.where(ImportedRecord.kind == "DEALS", ImportedRecord.source == imp.source))).all()}
        k.agreed = set((await db.execute(select(Agreement.opportunity_id))).scalars())
    if imp.kind == "CONSENT":
        held = select(Channel.contact_id, Channel.address_hash, Channel.id).where(Channel.redacted_at.is_(None))
        k.channels = {(contact, digest): id_ for contact, digest, id_ in (await db.execute(held)).all()}
        k.decided = {(channel, purpose) for channel, purpose in (await db.execute(select(Preference.channel_id, Preference.purpose))).all()}
    return k


async def check(db: AsyncSession, imp: Import, checked: list[Checked]) -> None:
    known = await _load(db, imp)
    stored = select(ImportedRecord.source_key).where(ImportedRecord.kind == imp.kind, ImportedRecord.source == imp.source)
    keys, in_file = set((await db.execute(stored)).scalars()), set()
    for c in (c for c in checked if c.code == OK):
        key = c.values["source_key"]
        if key in in_file or key in keys:
            c.code = "DUPLICATE_IN_FILE" if key in in_file else "DUPLICATE_SOURCE_KEY"
            continue
        try:
            c.found = _CHECKS[imp.kind](c.values, known)
        except _Bad as exc:
            c.code = str(exc)
            continue
        in_file.add(key)


def _contact(v: dict[str, str], known: _Known) -> Contact:
    contact = known.contacts.get(v["contact_key"])
    if contact is None:
        raise _Bad("UNKNOWN_CONTACT")
    return contact


def _deal(v: dict[str, str], known: _Known) -> dict[str, Any]:
    contact, stage = _contact(v, known), known.stages.get(v["stage"].lower())
    if stage is None:
        raise _Bad("UNKNOWN_STAGE")
    status, closed = _choice(v, "status", ("OPEN", "WON", "LOST"), "OPEN"), None
    owner = known.sellers.get(v["owner_email"].lower()) if v["owner_email"] else known.owners[contact.account_id]
    if owner is None or owner not in known.sellers.values():
        raise _Bad("INELIGIBLE_OWNER")
    if status != "OPEN":
        closed = _day(v, "closed_on")
        if closed > local_today():
            raise _Bad("INVALID_CLOSED_ON")
    if status == "LOST" and not v["loss_reason"]:
        raise _Bad("MISSING_LOSS_REASON")
    return {
        **_amount(v, "amount"), "contact": contact, "stage": stage, "status": status, "closed": closed, "owner_id": owner, "close_date": _day(v, "close_date"),
    }


def _agreement(v: dict[str, str], known: _Known) -> dict[str, Any]:
    deal = known.deals.get(v["deal_key"])
    if deal is None:
        raise _Bad("UNKNOWN_DEAL")
    if deal.id in known.agreed:
        raise _Bad("DUPLICATE_AGREEMENT")
    found, starts, ends = _amount(v, "annual_amount"), _day(v, "starts"), _day(v, "ends")
    status = _choice(v, "status", ("DRAFT", "ACTIVE"), "DRAFT")
    if ends < starts:
        raise _Bad("INVALID_ENDS")
    if found["currency"] != deal.currency_code:
        raise _Bad("CURRENCY_MISMATCH")
    if deal.status == "LOST" or (status == "ACTIVE" and deal.status != "WON"):
        raise _Bad("DEAL_NOT_WON")
    if status == "ACTIVE" and ends < local_today():
        status = "EXPIRED"
    known.agreed.add(deal.id)
    return {**found, "deal": deal, "starts": starts, "ends": ends, "status": status}


def _consent(v: dict[str, str], known: _Known) -> dict[str, Any]:
    contact, medium, purpose = _contact(v, known), v["medium"].lower(), _choice(v, "purpose", PURPOSES)
    try:
        address = addresses.normalize(medium, v["address"], v["country"].upper() or None)
    except addresses.AddressError as exc:
        raise _Bad(exc.code)
    channel = known.channels.get((contact.id, blind_index(addresses.index_form(medium, address))))
    if channel is None:
        raise _Bad("UNKNOWN_ADDRESS")
    decision = _choice(v, "decision", ("GRANTED", "DENIED", "WITHDRAWN", "UNKNOWN"), "UNKNOWN")
    if decision == "UNKNOWN":
        return {"decision": None}
    if (channel, purpose) in known.decided:
        raise _Bad("DUPLICATE_PREFERENCE")
    effective = _midnight(_day(v, "effective"))
    if effective > utc_now():
        raise _Bad("INVALID_EFFECTIVE")
    if decision == "GRANTED" and not v["evidence_ref"]:
        raise _Bad("MISSING_EVIDENCE_REF")  # permission without proof is not permission (FR-078)
    known.decided.add((channel, purpose))
    return {"decision": decision, "channel_id": channel, "purpose": purpose, "effective": effective}


_CHECKS = {"DEALS": _deal, "AGREEMENTS": _agreement, "CONSENT": _consent}


# ------------------------------------------------------------------ writing
async def insert(db: AsyncSession, imp: Import, good: list[Checked], user_id: uuid.UUID) -> int:
    branch = (await db.execute(select(Branch).where(Branch.id == imp.branch_id))).scalar_one()
    for c in good:
        row = await _WRITERS[imp.kind](db, imp, branch, c, user_id)
        db.add(ImportedRecord(import_id=imp.id, kind=imp.kind, source=imp.source, source_key=c.values["source_key"], record_id=row))
    await db.flush()
    return len(good)


async def _write_deal(db: AsyncSession, imp: Import, branch: Branch, c: Checked, user_id: uuid.UUID) -> uuid.UUID:
    f, v = c.found, c.values
    closed = _midnight(f["closed"]) if f["closed"] else None
    deal = Opportunity(
        branch_id=branch.id, doc_no=await next_number(db, "OPP", branch), doc_date=local_today(), status=f["status"], account_id=f["contact"].account_id,
        contact_id=f["contact"].id, owner_id=f["owner_id"], stage_id=f["stage"].id, amount=f["amount"], currency_code=f["currency"],
        probability=f["stage"].default_pct, close_date=f["close_date"], completed_at=closed, completed_by=user_id if closed else None, notes=v["notes"] or None,
    )
    db.add(deal)
    await db.flush()
    db.add(StageEvent(opportunity_id=deal.id, stage_id=deal.stage_id, entered=closed or utc_now(), branch_id=branch.id))
    if f["status"] == "LOST":
        db.add(Loss(opportunity_id=deal.id, reason=v["loss_reason"], competitor=v["competitor"] or "Unknown"))
    return deal.id


async def _write_agreement(db: AsyncSession, imp: Import, branch: Branch, c: Checked, user_id: uuid.UUID) -> uuid.UUID:
    f = c.found
    began = utc_now() if f["status"] != "DRAFT" else None
    row = Agreement(
        branch_id=f["deal"].branch_id, doc_no=await next_number(db, "AGR", branch), doc_date=local_today(), status=f["status"], opportunity_id=f["deal"].id,
        starts=f["starts"], ends=f["ends"], annual_amount=f["amount"], currency_code=f["currency"], notes=c.values["notes"] or None,
        approved_at=began, approved_by=user_id if began else None, completed_at=utc_now() if f["status"] == "EXPIRED" else None,
    )
    db.add(row)
    await db.flush()
    return row.id


async def _write_consent(db: AsyncSession, imp: Import, branch: Branch, c: Checked, user_id: uuid.UUID) -> Optional[uuid.UUID]:
    f = c.found
    if f["decision"] is None:  # unknown stays unknown: no permission is written, so nothing is sent
        return None
    row = Preference(**f)
    db.add(row)
    await db.flush()
    if f["decision"] == "GRANTED":
        db.add(Proof(preference_id=row.id, evidence_ref=c.values["evidence_ref"], captured=f["effective"]))
    if f["decision"] == "WITHDRAWN":
        db.add(Withdrawal(preference_id=row.id, received=f["effective"], origin=f"Import {imp.doc_no}"))
    return row.id


_WRITERS = {"DEALS": _write_deal, "AGREEMENTS": _write_agreement, "CONSENT": _write_consent}
