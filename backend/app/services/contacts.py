"""Contact matching and merging, and the rule for who may receive promotions."""
import uuid
from typing import Any, Sequence

from sqlalchemy import Select, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.deps import CurrentUser
from app.core.exceptions import conflict, field_error
from app.models.accounts import Account, Call, Channel, Contact, Merge
from app.models.sales import Meeting, Note, Task
from app.models.support import Case
from app.services import audit
from app.services.notify import notify_role

BULK = {"synchronize_session": False}

# Activity stays attached to the contact it happened with and is read through the merge (see lineage).
ACTIVITY_LEDGERS: list[Any] = [Call, Meeting, Note, Task, Case]


async def resolve(db: AsyncSession, contact: Contact) -> Contact:
    """FR-024: a retired contact redirects to its survivor. Merges keep the pointer one hop long."""
    if contact.merged_into_id is None:
        return contact
    return (await db.execute(select(Contact).where(Contact.id == contact.merged_into_id))).scalar_one()


async def lineage(db: AsyncSession, contact_id: uuid.UUID) -> list[uuid.UUID]:
    retired = (await db.execute(select(Contact.id).where(Contact.merged_into_id == contact_id))).scalars().all()
    return [contact_id, *retired]


async def activity_count(db: AsyncSession, contact_id: uuid.UUID) -> int:
    ids = await lineage(db, contact_id)
    return sum([(await db.execute(select(func.count(m.id)).where(m.contact_id.in_(ids)))).scalar_one() for m in ACTIVITY_LEDGERS])


def promotable_channels() -> Select[Any]:
    """FR-022: pending (unverified) destinations never receive promotions. Senders use consent.sendable, which starts here."""
    return select(Channel).join(Contact, Contact.id == Channel.contact_id).where(Channel.verified, Contact.merged_into_id.is_(None))


async def merge(db: AsyncSession, user: CurrentUser, account: Account, survivor_id: uuid.UUID, retired_id: uuid.UUID, reason: str) -> Merge:
    if survivor_id == retired_id:
        raise field_error("retired_id", "Choose two different contacts")
    # Fixed lock order: two opposite merges of the same pair queue instead of deadlocking.
    stmt = select(Contact).where(Contact.id.in_([survivor_id, retired_id])).order_by(Contact.id).with_for_update()
    found = {c.id: c for c in (await db.execute(stmt)).scalars()}
    for name, cid in (("survivor_id", survivor_id), ("retired_id", retired_id)):
        if cid not in found:
            raise field_error(name, "Contact not found in this workspace", "INVALID_REFERENCE")
        if found[cid].merged_into_id is not None:
            raise conflict("INVALID_STATE", "One of these contacts was already merged")
        if found[cid].redacted_at is not None:
            raise conflict("INVALID_STATE", "One of these contacts was erased")
    survivor, retired = found[survivor_id], found[retired_id]
    if survivor.account_id != account.id:
        raise field_error("survivor_id", "The surviving contact must belong to this account", "INVALID_REFERENCE")

    kept = set((await db.execute(select(Channel.address_hash).where(Channel.contact_id == survivor.id))).scalars())
    moved = 0
    for ch in (await db.execute(select(Channel).where(Channel.contact_id == retired.id))).scalars():
        if ch.address_hash not in kept:  # an identical channel stays on the retired record as evidence
            ch.contact_id = survivor.id
            moved += 1
    await db.execute(update(Contact).where(Contact.merged_into_id == retired.id).values(merged_into_id=survivor.id), execution_options=BULK)
    retired.merged_into_id = survivor.id
    row = Merge(survivor_id=survivor.id, retired_id=retired.id, reason=reason, branch_id=user.branch_id)
    db.add(row)
    await db.flush()
    await audit.record(
        db, user, "merge", "contacts", survivor.id, after={"survivor_id": str(survivor.id), "retired_id": str(retired.id), "channels_moved": moved}, reason=reason
    )
    return row


async def match(db: AsyncSession, account: Account) -> tuple[list[dict[str, Any]], int]:
    """BR-ACC-02: report possible duplicates of this account's contacts; never merge here."""
    active = Contact.merged_into_id.is_(None) & Contact.redacted_at.is_(None)
    mine: Sequence[Contact] = (await db.execute(select(Contact).where(Contact.account_id == account.id, active).limit(500))).scalars().all()
    ids = {c.id for c in mine}
    if not ids:
        return [], 0
    folded = {c.full_name.strip().lower() for c in mine}
    hashes = select(Channel.address_hash).where(Channel.contact_id.in_(ids), Channel.redacted_at.is_(None))
    sharing = select(Channel.contact_id).where(Channel.address_hash.in_(hashes), Channel.redacted_at.is_(None))
    stmt = select(Contact).where(active, func.lower(Contact.full_name).in_(folded) | Contact.id.in_(sharing)).limit(1000)
    pool = {c.id: c for c in (*mine, *(await db.execute(stmt)).scalars())}
    channels: dict[uuid.UUID, dict[str, bool]] = {i: {} for i in pool}
    for ch in (await db.execute(select(Channel).where(Channel.contact_id.in_(pool)))).scalars():
        channels[ch.contact_id][ch.address_hash] = ch.verified

    pairs, seen = [], set()
    for a in mine:
        for b in pool.values():
            key = tuple(sorted((str(a.id), str(b.id))))
            if a.id == b.id or key in seen:
                continue
            seen.add(key)
            shared = channels[a.id].keys() & channels[b.id].keys()
            same_name = a.full_name.strip().lower() == b.full_name.strip().lower()
            if any(channels[a.id][h] and channels[b.id][h] for h in shared):
                basis = "SHARED_VERIFIED_CHANNEL"
            elif shared:
                basis = "SHARED_UNVERIFIED_CHANNEL"
            elif same_name:
                basis = "SAME_NAME_ONLY"
            else:
                continue
            pairs.append({
                "contact_id": str(a.id), "contact_name": a.full_name, "candidate_id": str(b.id), "candidate_name": b.full_name,
                "candidate_account_id": str(b.account_id), "basis": basis, "decision": "REVIEW",
            })
    if pairs:
        await notify_role(
            db, rbac.STEWARD, "Possible duplicate contacts to review", f"{account.legal_name}: {len(pairs)}",
            f"/accounts?open={account.id}", topic=f"match:{account.id}",
        )
    return pairs, len(mine)
