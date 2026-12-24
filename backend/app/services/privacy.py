"""Erasure, legal holds and the copy of a person's data (BR-CNS-02, FR-082, FR-084)."""
import uuid
from typing import Any, Sequence

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import Account, Call, Channel, Contact, Hold
from app.models.base import utc_now
from app.models.campaigns import Recipient
from app.models.platform import Notification
from app.models.privacy import Preference, PrivacyRequest, Proof, Withdrawal
from app.models.sales import Conversion, Lead, Meeting, Note, Opportunity, Task
from app.models.support import Case
from app.services import support
from app.services.contacts import lineage
from app.services.crud import dump
from app.services.reminders import external_notes

ERASED = "Erased"


async def held(db: AsyncSession, contact_ids: Sequence[uuid.UUID]) -> bool:
    stmt = select(Hold.id).where(Hold.contact_id.in_(contact_ids), Hold.released_at.is_(None)).limit(1)
    return (await db.execute(stmt)).scalar_one_or_none() is not None


def _erase_channel(channel: Channel) -> None:
    """Keep only the keyed hash: it cannot be read back, and it keeps a withdrawal in force if the address returns."""
    channel.address = channel.original_input = ERASED
    channel.verified, channel.redacted_at = False, utc_now()


async def _mark(db: AsyncSession, channel_ids: Sequence[uuid.UUID], state: str) -> None:
    for p in (await db.execute(select(Preference).where(Preference.channel_id.in_(channel_ids)))).scalars():
        p.erasure = state


async def redact_channel(db: AsyncSession, channel: Channel) -> str:
    """One address of a person, or nothing at all while a legal hold is active."""
    if await held(db, await whole_person(db, channel.contact_id)):
        await _mark(db, [channel.id], "DEFERRED")
        return "DEFERRED"
    _erase_channel(channel)
    await _mark(db, [channel.id], "REDACTED")
    return "REDACTED"


async def whole_person(db: AsyncSession, contact_id: uuid.UUID) -> list[uuid.UUID]:
    """The contact, its survivor and everything merged into it."""
    contact = (await db.execute(select(Contact).where(Contact.id == contact_id))).scalar_one()
    return await lineage(db, contact.merged_into_id or contact.id)


async def erase_contact(db: AsyncSession, contact_id: uuid.UUID) -> str:
    """Remove personal data and keep what must stay: decisions, evidence references, deals, signatures and the audit trail."""
    ids = await whole_person(db, contact_id)
    # Placing a hold locks the same rows, so a hold and an erasure cannot cross.
    contacts = (await db.execute(select(Contact).where(Contact.id.in_(ids)).order_by(Contact.id).with_for_update())).scalars().all()
    channels = (await db.execute(select(Channel).where(Channel.contact_id.in_(ids)))).scalars().all()
    if await held(db, ids):
        await _mark(db, [c.id for c in channels], "DEFERRED")
        return "DEFERRED"
    now, hashes = utc_now(), {c.address_hash for c in channels}
    for c in contacts:
        c.full_name, c.external_key, c.external_source, c.redacted_at = ERASED, None, None, now
    for ch in channels:
        _erase_channel(ch)
    await _mark(db, [c.id for c in channels], "REDACTED")
    for note in (await db.execute(select(Note).where(Note.contact_id.in_(ids)))).scalars():
        note.body = ERASED
    for task in (await db.execute(select(Task).where(Task.contact_id.in_(ids)))).scalars():
        task.subject, task.notes = ERASED, None
        await db.execute(
            update(Notification).where(Notification.href == f"/tasks?open={task.id}").values(message=task.doc_no), execution_options={"synchronize_session": False}
        )
    for case in (await db.execute(select(Case).where(Case.contact_id.in_(ids)))).scalars():
        case.subject, case.notes, case.text_key = ERASED, None, None  # without its key the reply text is unreadable
    converted = select(Conversion.lead_id).where(Conversion.contact_id.in_(ids))
    for lead in (await db.execute(select(Lead).where(or_(Lead.id.in_(converted), Lead.address_hash.in_(hashes))))).scalars():
        lead.prospect_name = lead.channel_address = lead.original_input = ERASED
        lead.notes = None
    await db.flush()
    return "REDACTED"


async def person_file(db: AsyncSession, contact_id: uuid.UUID) -> dict[str, Any]:
    """Everything held about the person. Internal notes stay inside (FR-060)."""
    ids = await whole_person(db, contact_id)

    async def rows(model: Any, *fields: str, where: Any = None) -> list[Any]:
        stmt = select(model).where(model.contact_id.in_(ids) if where is None else where).order_by(model.created_at)
        return [dump(r, *fields) for r in (await db.execute(stmt)).scalars()]

    cases = []
    for case in (await db.execute(select(Case).where(Case.contact_id.in_(ids)).order_by(Case.created_at))).scalars().all():
        replies = [{"message": support.unseal(case.text_key, r.message), "sent": r.created_at.isoformat()} for r in await support.public_replies(db, case)]
        cases.append({**dump(case, "doc_no", "subject", "status", "created_at", "resolution_code"), "replies": replies})
    mine = select(Preference.id).join(Channel, Channel.id == Preference.channel_id).where(Channel.contact_id.in_(ids))
    company = select(Contact.account_id).where(Contact.id.in_(ids))
    return {
        "contacts": await rows(Contact, "full_name", "preferred_language", "created_at", where=Contact.id.in_(ids)),
        "accounts": await rows(Account, "legal_name", "province", where=Account.id.in_(company)),
        "channels": await rows(Channel, "medium", "address", "verified", "created_at"),
        "preferences": await rows(Preference, "purpose", "decision", "effective", where=Preference.id.in_(mine)),
        "proofs": await rows(Proof, "evidence_ref", "captured", where=Proof.preference_id.in_(mine)),
        "withdrawals": await rows(Withdrawal, "received", "origin", where=Withdrawal.preference_id.in_(mine)),
        "deals": await rows(Opportunity, "doc_no", "status", "amount", "currency_code", "close_date"),
        "calls": await rows(Call, "created_at", "duration_seconds", "outcome"),
        "meetings": await rows(Meeting, "starts", "ends"),
        "tasks": await rows(Task, "doc_no", "subject", "due", "status"),
        "notes": [dump(n, "body", "created_at") for n in await external_notes(db, ids)],
        "cases": cases,
        "promotions": await rows(
            Recipient, "created_at", "sent_at", "delivery_state", where=Recipient.channel_id.in_(select(Channel.id).where(Channel.contact_id.in_(ids)))
        ),
        "privacy_requests": await rows(PrivacyRequest, "doc_no", "request_type", "status", "doc_date"),
    }
