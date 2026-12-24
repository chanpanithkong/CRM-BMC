"""The account timeline (SRS 6.1): calls, meetings, cases and deal events in one list, newest first, by UTC time and then UUID."""
import uuid
from datetime import datetime
from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1._sales import by_contact
from app.api.v1.accounts import accounts
from app.api.v1.pipeline import scope_deals
from app.api.v1.support import scope_cases
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import field_error
from app.models.accounts import Call, Contact
from app.models.sales import Meeting, Opportunity, Stage, StageEvent
from app.models.support import Case
from app.services.crud import ok, plain
from app.services.lookup import names, user_names

router = APIRouter(prefix="/accounts", tags=["Account"])
Position = tuple[datetime, uuid.UUID, str]


def _sources(user: CurrentUser, account_id: uuid.UUID) -> dict[str, tuple[Any, Any, Any, Any]]:
    """kind: query, moment, id, and the values the line shows. Each part keeps the scope and the permission of its own list."""
    mine = select(Contact.id).where(Contact.account_id == account_id)
    people = or_(Contact.account_id == account_id, Contact.merged_into_id.in_(mine))

    def about(model: Any) -> Any:
        return model.contact_id.in_(select(Contact.id).where(people))

    out: dict[str, tuple[Any, Any, Any, Any]] = {}
    if user.can("act", "view"):
        out["CALL"] = by_contact(Call)(select(Call), user).where(about(Call)), Call.created_at, Call.id, lambda r: {
            "detail": r.outcome, "seconds": r.duration_seconds, "contact_id": r.contact_id, "by": r.created_by, "href": f"/calls?open={r.id}"}
        out["MEETING"] = by_contact(Meeting)(select(Meeting), user).where(about(Meeting)), Meeting.starts, Meeting.id, lambda r: {
            "ends": r.ends, "contact_id": r.contact_id, "by": r.created_by, "href": f"/meetings?open={r.id}"}
    if user.can("sup", "view"):
        cases = scope_cases(select(Case), user).where(about(Case))

        def show_case(r: Case) -> dict[str, Any]:
            return {"ref": r.doc_no, "title": r.subject, "detail": r.priority, "contact_id": r.contact_id, "href": f"/cases?open={r.id}"}

        out["CASE_OPENED"] = cases, Case.created_at, Case.id, show_case
        out["CASE_RESOLVED"] = cases.where(Case.completed_at.is_not(None)), Case.completed_at, Case.id, show_case
    if user.can("opp", "view"):
        deals = scope_deals(select(Opportunity), user).where(Opportunity.account_id == account_id)

        def show_deal(r: Opportunity) -> dict[str, Any]:
            return {"ref": r.doc_no, "amount": r.amount, "currency": r.currency_code, "contact_id": r.contact_id, "href": f"/opportunities?open={r.id}"}

        out["DEAL_CREATED"] = deals, Opportunity.created_at, Opportunity.id, lambda r: {**show_deal(r), "by": r.created_by}
        for status in ("WON", "LOST"):
            closed = deals.where(Opportunity.status == status, Opportunity.completed_at.is_not(None))
            out[f"DEAL_{status}"] = closed, Opportunity.completed_at, Opportunity.id, lambda r: {**show_deal(r), "by": r.completed_by}
        moves = select(StageEvent).where(StageEvent.opportunity_id.in_(deals.with_only_columns(Opportunity.id)))
        out["DEAL_STAGE"] = moves, StageEvent.entered, StageEvent.id, lambda r: {
            "opportunity_id": r.opportunity_id, "stage_id": r.stage_id, "by": r.created_by, "href": f"/opportunities?open={r.opportunity_id}"}
    return out


def _read(cursor: str) -> Position:
    try:
        at, id_, kind = cursor.split("~")
        moment = datetime.fromisoformat(at)
        if moment.tzinfo is None:
            raise ValueError
        return moment, uuid.UUID(id_), kind
    except ValueError:
        raise field_error("cursor", "Use the cursor of the previous answer")


@router.get("/{id}/timeline")
async def timeline(
    id: uuid.UUID,  # noqa: A002
    cursor: Annotated[Optional[str], Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    user: CurrentUser = Depends(require_permission("acc", "view")),
    db: AsyncSession = Depends(get_db),
):
    account = await accounts.fetch(db, user, id)
    after = _read(cursor) if cursor else None
    found: list[tuple[Position, dict[str, Any]]] = []
    for kind, (stmt, moment, key, show) in _sources(user, account.id).items():
        if after:
            at, last, last_kind = after
            same = key <= last if kind < last_kind else key < last
            stmt = stmt.where(or_(moment < at, and_(moment == at, same)))
        # The newest of each part are enough to know the newest of all.
        for row in (await db.execute(stmt.order_by(moment.desc(), key.desc()).limit(limit + 1))).scalars():
            found.append(((getattr(row, moment.key), row.id, kind), show(row)))
    found.sort(key=lambda f: f[0], reverse=True)
    page = found[:limit]

    deals = await names(db, Opportunity.id, Opportunity.doc_no, {s.get("opportunity_id") for _, s in page})
    stages = await names(db, Stage.id, Stage.label, {s.get("stage_id") for _, s in page})
    contacts = await names(db, Contact.id, Contact.full_name, {s.get("contact_id") for _, s in page})
    staff = await user_names(db, {s.get("by") for _, s in page})
    items = []
    for (at, id_, kind), s in page:
        s = {
            "ref": deals.get(s.get("opportunity_id")), "title": stages.get(s.get("stage_id")), "detail": None, "seconds": None, "ends": None, "amount": None, "currency": None,
            **s, "contact_name": contacts.get(s.get("contact_id")), "by_name": staff.get(s.get("by")),
        }
        for hidden in ("opportunity_id", "stage_id", "contact_id", "by"):
            s.pop(hidden, None)
        items.append({"id": str(id_), "kind": kind, "at": at.isoformat(), **{k: plain(v) for k, v in s.items()}})
    older = None
    if len(found) > limit:
        at, id_, kind = page[-1][0]
        older = f"{at.isoformat()}~{id_}~{kind}"
    return ok({"items": items, "next": older})
