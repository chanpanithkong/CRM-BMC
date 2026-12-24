"""Agreements coming to an end (BR-REN-01), milestones and expiry."""
import uuid
from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.access import Branch, User
from app.models.accounts import Account, Contact
from app.models.base import utc_now
from app.models.platform import Notification
from app.models.renewals import Agreement, AgreementMilestone, Renewal
from app.models.sales import Opportunity, Stage, StageEvent
from app.services import audit
from app.services.contacts import resolve
from app.services.lookup import eligible_sellers
from app.services.numbering import local_today, next_number
from app.services.support import tell_managers

BULK = {"synchronize_session": False}


async def notice_date(db: AsyncSession, agreement: Agreement) -> date:
    """The first day on which the renewal deal may exist."""
    days = (await db.execute(select(Branch.renewal_notice_days).where(Branch.id == agreement.branch_id))).scalar_one()
    return agreement.ends - timedelta(days=days)


async def existing(db: AsyncSession, agreement: Agreement) -> Optional[Renewal]:
    return (await db.execute(select(Renewal).where(Renewal.agreement_id == agreement.id, Renewal.cycle == agreement.ends))).scalar_one_or_none()


async def _owner(db: AsyncSession, deal: Opportunity, account: Account, branch_id: uuid.UUID) -> Optional[uuid.UUID]:
    """The seller of the first deal, else the account's owner. Nobody who has left gets new work (FR-006, FR-016)."""
    able = set((await db.execute(eligible_sellers(branch_id).with_only_columns(User.id))).scalars())
    return next((u for u in (deal.owner_id, account.owner_id) if u in able), None)


async def live_contact(db: AsyncSession, deal: Opportunity) -> Optional[uuid.UUID]:
    contact = await resolve(db, (await db.execute(select(Contact).where(Contact.id == deal.contact_id))).scalar_one())
    if contact.redacted_at is None and contact.account_id == deal.account_id:
        return contact.id
    stmt = select(Contact.id).where(Contact.account_id == deal.account_id, Contact.merged_into_id.is_(None), Contact.redacted_at.is_(None))
    return (await db.execute(stmt.order_by(Contact.created_at).limit(1))).scalar_one_or_none()


async def renew(db: AsyncSession, agreement: Agreement, actor: Any) -> Optional[Renewal]:
    """One new deal per agreement and expiry date, linked to both. Caller holds the agreement's lock, checked the date, and commits.

    None: nobody or no contact is left to carry the deal, and the branch managers were told."""
    found = await existing(db, agreement)
    if found:
        return found
    old = (await db.execute(select(Opportunity).where(Opportunity.id == agreement.opportunity_id))).scalar_one()
    account = (await db.execute(select(Account).where(Account.id == old.account_id))).scalar_one()
    owner_id, contact_id = await _owner(db, old, account, agreement.branch_id), await live_contact(db, old)
    if owner_id is None or contact_id is None:
        await tell_managers(db, agreement.branch_id, "Renewal needs a seller or a contact", agreement.doc_no, f"/agreements?open={agreement.id}", f"renewal:{agreement.id}")
        return None
    stage = (await db.execute(select(Stage).order_by(Stage.default_pct, Stage.created_at).limit(1))).scalar_one()
    branch = (await db.execute(select(Branch).where(Branch.id == agreement.branch_id))).scalar_one()
    deal = Opportunity(
        branch_id=branch.id, doc_no=await next_number(db, "OPP", branch), doc_date=local_today(), status="OPEN", account_id=old.account_id, contact_id=contact_id,
        owner_id=owner_id, stage_id=stage.id, amount=agreement.annual_amount, currency_code=agreement.currency_code, probability=stage.default_pct,
        close_date=agreement.ends, source_id=old.source_id, notes=f"Renewal of {agreement.doc_no}",
    )
    db.add(deal)
    await db.flush()
    row = Renewal(agreement_id=agreement.id, opportunity_id=deal.id, cycle=agreement.ends)
    db.add_all([
        row, StageEvent(opportunity_id=deal.id, stage_id=stage.id, entered=utc_now(), branch_id=branch.id),
        Notification(user_id=owner_id, title="Renewal deal created", message=f"{deal.doc_no} · {agreement.doc_no}", href=f"/opportunities?open={deal.id}", topic=f"renewal:{agreement.id}"),
    ])
    await db.flush()
    await audit.record(db, actor, "renew", "agreements", agreement.id, after={"opportunity_id": str(deal.id), "cycle": agreement.ends.isoformat()})
    return row


async def daily(db: AsyncSession, today: Optional[date] = None) -> tuple[int, int]:
    """Create the renewal deals whose notice date has come, then expire agreements past their last day."""
    today, made, expired = today or local_today(), 0, 0
    for agreement in (await db.execute(select(Agreement).where(Agreement.status == "ACTIVE").order_by(Agreement.ends).with_for_update())).scalars().all():
        if await notice_date(db, agreement) <= today and await existing(db, agreement) is None:
            made += await renew(db, agreement, audit.system(db, agreement.branch_id)) is not None
        if agreement.ends < today:
            agreement.status, agreement.completed_at = "EXPIRED", utc_now()
            await db.flush()
            expired += 1
            await audit.record(db, audit.system(db, agreement.branch_id), "expire", "agreements", agreement.id, {"status": "ACTIVE"}, {"status": "EXPIRED"})
    return made, expired


async def announce_milestones(db: AsyncSession, today: Optional[date] = None) -> int:
    """FR-114: the owner hears once per due date, however often this runs."""
    now = utc_now()
    due = select(AgreementMilestone, Agreement.doc_no).join(Agreement, Agreement.id == AgreementMilestone.agreement_id).where(
        AgreementMilestone.notified_at.is_(None), AgreementMilestone.due_on <= (today or local_today()))
    sent = 0
    for m, doc_no in (await db.execute(due)).all():
        claim = update(AgreementMilestone).where(AgreementMilestone.id == m.id, AgreementMilestone.notified_at.is_(None)).values(
            notified_at=now, row_version=AgreementMilestone.row_version + 1)
        if (await db.execute(claim, execution_options=BULK)).rowcount:  # type: ignore[attr-defined]
            db.add(Notification(user_id=m.owner_id, title="Milestone due", message=f"{doc_no}" + (f": {m.label}" if m.label else ""), href=f"/milestones?open={m.id}", topic=f"milestone:{m.id}"))
            sent += 1
        await db.commit()
    return sent
