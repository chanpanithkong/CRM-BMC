from fastapi import APIRouter, Depends
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.accounts import _visible_contacts, scope_channels, visible_accounts
from app.api.v1.activities import scope_tasks
from app.api.v1.leads import scope_leads
from app.api.v1.pipeline import visible_deals
from app.api.v1.quotes import awaiting_answer, needs_approval, visible_quotes
from app.core.database import get_db
from app.core.deps import CurrentUser, authenticated
from app.models.access import AccessEvent, User
from app.models.accounts import Channel, Contact
from app.models.governance import AuditEvent, Export
from app.models.base import utc_now
from app.models.integration import Import, OutboxEvent
from app.models.privacy import PrivacyRequest
from app.models.sales import Lead, Opportunity, Task
from app.services.crud import ok

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
async def summary(user: CurrentUser = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    """Counts limited to the caller's permissions and record scope; each links to its source list."""
    cards: list[tuple[str, str, Select]] = []
    if user.can("acc", "view"):
        cards += [
            ("Accounts", "/accounts", visible_accounts(user)),
            ("Active contacts", "/contacts", _visible_contacts(user).where(Contact.merged_into_id.is_(None))),
            ("Pending channels", "/channels?filter=verified:false", scope_channels(select(Channel.id).where(~Channel.verified), user)),
        ]
    if user.can("lea", "view"):
        cards.append(("New leads", "/leads?filter=status:NEW", scope_leads(select(Lead.id).where(Lead.status == "NEW"), user)))
    if user.can("opp", "view"):
        cards.append(("Open deals", "/opportunities?filter=status:OPEN", visible_deals(user).where(Opportunity.status == "OPEN")))
    if user.can("qte", "view"):
        if user.can("qte", "approve"):
            cards.append(("Quotes to approve", "/quotes?filter=needs_approval:true", visible_quotes(user).where(needs_approval())))
        cards.append(("Offers awaiting an answer", "/quotes?filter=awaiting_answer:true", visible_quotes(user).where(awaiting_answer())))
    if user.can("act", "view"):
        cards += [
            ("Open tasks", "/tasks?filter=status:OPEN", scope_tasks(select(Task.id).where(Task.status == "OPEN"), user)),
            ("Overdue tasks", "/tasks?filter=overdue:true", scope_tasks(select(Task.id).where(Task.status == "OPEN", Task.due < utc_now()), user)),
        ]
    if user.can("cns", "update"):
        cards.append(("Open privacy requests", "/privacy-requests", select(PrivacyRequest.id).where(PrivacyRequest.status != "COMPLETED")))
    if user.can("iam", "view"):
        cards += [
            ("Active users", "/users?filter=active:true", select(User.id).where(User.active)),
            ("Failed sign-ins", "/access-events?filter=outcome:LOGIN_FAILED", select(AccessEvent.id).where(AccessEvent.outcome == "LOGIN_FAILED")),
        ]
    if user.can("int", "view"):
        cards += [
            ("Imports to commit", "/imports?filter=status:VALIDATED", select(Import.id).where(Import.status == "VALIDATED")),
            ("Undelivered events", "/outbox", select(OutboxEvent.id).where(OutboxEvent.delivered_at.is_(None))),
        ]
    if user.can("aud", "view"):
        cards.append(("Audit events", "/audit-events", select(AuditEvent.id)))
    if user.can("aud", "export"):
        cards.append(("Exports approved for you", "/exports", select(Export.id).where(Export.requester_id == user.id, Export.expires_at > utc_now())))
    return ok([
        {"label": label, "href": href, "value": (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()}
        for label, href, stmt in cards
    ])
