"""Appendix F: an invoice of the external billing system is compared with the revision the customer accepted. This app never issues one."""
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.models.integration import Connector, OutboxEvent
from app.models.quotes import ExternalInvoice, Quote
from app.models.sales import Opportunity
from app.services import audit
from app.services.notify import notify_role
from app.services.support import tell_managers


@dataclass(frozen=True)
class Stated:
    """What the billing system says about its invoice."""

    invoice_id: str
    revision: int
    currency: str
    total: Decimal


async def _quote(db: AsyncSession, event: Optional[OutboxEvent]) -> Optional[Quote]:
    """The accepted revision that was sent to billing with this event."""
    if event is None or not event.payload_ref.startswith("quotes/"):
        return None
    return (await db.execute(select(Quote).where(Quote.id == uuid.UUID(event.payload_ref.split("/")[1])))).scalar_one_or_none()


async def _problems(db: AsyncSession, row: ExternalInvoice, quote: Optional[Quote]) -> list[str]:
    if quote is None:
        return ["UNKNOWN_DEAL"]
    found = []
    if quote.status != "ACCEPTED":
        found.append("NOT_ACCEPTED")
    if row.revision != quote.revision:
        found.append("WRONG_REVISION")
    if row.currency != quote.currency_code:
        found.append("WRONG_CURRENCY")
    if row.total != quote.total:
        found.append("WRONG_TOTAL")
    other = select(ExternalInvoice.id).where(ExternalInvoice.quote_id == quote.id, ExternalInvoice.id != row.id).limit(1)
    if (await db.execute(other)).scalar_one_or_none():
        found.append("SECOND_INVOICE")
    return found


async def record(db: AsyncSession, connector: Connector, event: Optional[OutboxEvent], reference: str, stated: Stated) -> bool:
    """Returns False when nothing new was said. Anything that does not fit waits for a sales manager. Caller commits."""
    same = select(ExternalInvoice).where(ExternalInvoice.connector_id == connector.id, ExternalInvoice.external_id == stated.invoice_id)
    row = (await db.execute(same.with_for_update())).scalar_one_or_none()
    facts = {"reference": reference, "revision": stated.revision, "currency": stated.currency, "total": stated.total}
    before = {k: getattr(row, k) for k in (*facts, "status")} if row else None
    if row and all(getattr(row, k) == v for k, v in facts.items()):
        return False
    quote = await _quote(db, event)
    deal = (await db.execute(select(Opportunity).where(Opportunity.id == quote.opportunity_id))).scalar_one() if quote else None
    if row is None:
        row = ExternalInvoice(id=uuid.uuid4(), connector_id=connector.id, external_id=stated.invoice_id)
        db.add(row)
    for name, value in facts.items():
        setattr(row, name, value)
    row.quote_id, row.opportunity_id, row.branch_id = (quote.id, deal.id, deal.branch_id) if quote and deal else (None, None, None)
    problems = await _problems(db, row, quote) + (["CHANGED"] if before and before["status"] == "MATCHED" else [])
    row.status, row.problems = "QUARANTINED" if problems else "MATCHED", problems
    row.resolution = row.resolved_at = row.resolved_by = None
    await db.flush()
    actor = audit.system(db, row.branch_id)
    if problems:
        text, link, topic = f"{stated.invoice_id}: {', '.join(problems)}", f"/invoices?open={row.id}", f"invoice:{row.id}"
        if row.branch_id:
            await tell_managers(db, row.branch_id, "Invoice does not match the accepted quote", text, link, topic)
        else:
            await notify_role(db, rbac.MANAGER, "Invoice does not match the accepted quote", text, link, topic, "WARNING")
    after = {**facts, "total": str(stated.total), "status": row.status, "problems": problems}
    await audit.record(db, actor, "invoice_reported", "external_invoices", row.id, {**before, "total": str(before["total"])} if before else None, after)
    return True
