"""M04 Pipeline: opportunities, stages, stage events, losses and stakeholders."""
import uuid
from datetime import date
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1._sales import assignees, choices, own_documents, require_assignee, require_contact, through_merge
from app.api.v1.accounts import _require_account
from app.api.v1.leads import Currency, Money, Notes, _flush
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error
from app.models.accounts import Account, Contact
from app.models.base import utc_now
from app.models.sales import Loss, Opportunity, Source, Stage, StageEvent, Stakeholder
from app.services import audit, pipeline
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, expect_version, ok, plain
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names
from app.services.numbering import local_today, next_number

Percent = Annotated[int, Field(ge=0, le=100)]  # VR-01
scope_deals = own_documents(Opportunity)


def visible_deals(user):
    return scope_deals(select(Opportunity.id), user)


# ------------------------------------------------------------------ stages (API-OPP-009 to 013)
class StageCreate(Body):
    label: Text255
    default_pct: Percent


class StageUpdate(Versioned):
    label: Optional[Text255] = None
    default_pct: Optional[Percent] = None


stages = Resource(
    path="stages", model=Stage, module="opp", label="Stage", api="API-OPP-009–013", fields=("label", "default_pct"), search=(Stage.label,),
    sorts=("label", "default_pct"), default_sort="default_pct", create=StageCreate, update=StageUpdate,
    duplicate=("DUPLICATE_STAGE", "A stage with this label already exists"),
)


async def _stage(db: AsyncSession, stage_id: uuid.UUID) -> Stage:
    stage = (await db.execute(select(Stage).where(Stage.id == stage_id))).scalar_one_or_none()
    if stage is None:
        raise field_error("stage_id", "Stage not found in this workspace", "INVALID_REFERENCE")
    return stage


# ------------------------------------------------------------------ opportunities (API-OPP-001 to 008)
class OpportunityCreate(Body):
    account_id: uuid.UUID
    contact_id: uuid.UUID
    owner_id: uuid.UUID
    stage_id: uuid.UUID
    amount: Money
    currency_code: Currency = "USD"
    probability: Percent
    close_date: date
    notes: Optional[Notes] = None


class OpportunityUpdate(Versioned):
    contact_id: Optional[uuid.UUID] = None
    owner_id: Optional[uuid.UUID] = None
    stage_id: Optional[uuid.UUID] = None
    amount: Optional[Money] = None
    currency_code: Optional[Currency] = None
    probability: Optional[Percent] = None
    close_date: Optional[date] = None
    notes: Optional[Notes] = None


async def _account_contact(db, user, account_id, contact_id) -> uuid.UUID:
    contact = await require_contact(db, user, contact_id)
    if contact.account_id != account_id:
        raise field_error("contact_id", "The contact belongs to another account", "INVALID_REFERENCE")
    return contact.id


async def _new_deal(db, user, values):
    await _require_account(db, user, values["account_id"])
    values["contact_id"] = await _account_contact(db, user, values["account_id"], values["contact_id"])
    await require_assignee(db, assignees(user), values["owner_id"])
    await _stage(db, values["stage_id"])
    values.update(branch_id=user.branch_id, doc_no=await next_number(db, "OPP", user.branch), doc_date=local_today(), status="OPEN")


async def _edit_deal(db, user, row, changes):
    if row.status != "OPEN":
        raise conflict("INVALID_STATE", "This deal is closed and can no longer be edited")
    if changes.get("contact_id", row.contact_id) != row.contact_id:
        changes["contact_id"] = await _account_contact(db, user, row.account_id, changes["contact_id"])
    if changes.get("owner_id", row.owner_id) != row.owner_id:
        await require_assignee(db, assignees(user), changes["owner_id"])
    if changes.get("stage_id", row.stage_id) != row.stage_id:
        stage = await _stage(db, changes["stage_id"])
        changes.setdefault("probability", stage.default_pct)
        db.add(StageEvent(opportunity_id=row.id, stage_id=stage.id, entered=utc_now(), branch_id=row.branch_id))  # FR-044


async def _deal_names(db, user, rows):
    accounts = await names(db, Account.id, Account.legal_name, {r.account_id for r in rows})
    people = await names(db, Contact.id, Contact.full_name, {r.contact_id for r in rows})
    owners = await user_names(db, {r.owner_id for r in rows})
    labels = await names(db, Stage.id, Stage.label, {r.stage_id for r in rows})
    origins = await names(db, Source.id, Source.label, {r.source_id for r in rows})
    return [
        {
            "account_name": accounts.get(r.account_id), "contact_name": people.get(r.contact_id), "owner_name": owners.get(r.owner_id),
            "stage_label": labels.get(r.stage_id), "source_label": origins.get(r.source_id), "weighted_amount": plain(pipeline.weighted(r)),
        }
        for r in rows
    ]


async def _deal_detail(db, user, row, data):
    loss = (await db.execute(select(Loss).where(Loss.opportunity_id == row.id))).scalar_one_or_none()
    data["loss"] = {"id": str(loss.id), "reason": loss.reason, "competitor": loss.competitor} if loss else None


opportunities = Resource(
    path="opportunities", model=Opportunity, module="opp", label="Opportunity", api="API-OPP-001–008",
    fields=(
        "doc_no", "doc_date", "status", "account_id", "contact_id", "owner_id", "branch_id", "stage_id", "source_id", "amount", "currency_code",
        "probability", "close_date", "notes",
    ),
    search=(Opportunity.doc_no, Opportunity.notes),
    filters={
        "status": Opportunity.status, "stage_id": Opportunity.stage_id, "account_id": Opportunity.account_id, "owner_id": Opportunity.owner_id,
        "currency_code": Opportunity.currency_code, "contact_id": through_merge(Opportunity.contact_id),
    },
    sorts=("doc_no", "doc_date", "amount", "probability", "close_date", "status"), create=OpportunityCreate, update=OpportunityUpdate,
    scope=scope_deals, before_create=_new_deal, before_update=_edit_deal, enrich=_deal_names, detail=_deal_detail,
)
deals_router = APIRouter(prefix="/opportunities", tags=["Opportunity"], route_class=IdempotentRoute)
can_view, can_act = require_permission("opp", "view"), require_permission("opp", "update")


@deals_router.get("/owners")
async def deal_owners(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the owner field."""
    return await choices(db, assignees(user), q)


async def _totals(db, user):
    return [{k: v if k == "deals" else plain(v) for k, v in t.items()} for t in await pipeline.totals(db, visible_deals(user))]


@deals_router.get("/forecast")
async def forecast_totals(user: CurrentUser = Depends(can_view), db: AsyncSession = Depends(get_db)):
    """Open pipeline in the caller's scope, per currency."""
    return ok(await _totals(db, user))


class ForecastRequest(Versioned):
    pass


@deals_router.post("/{id}/forecast")
async def forecast(id: uuid.UUID, payload: ForecastRequest, user: CurrentUser = Depends(can_view), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-OPP-005, BR-OPP-01: this deal's contribution and the open totals it belongs to. Changes nothing."""
    deal = await opportunities.fetch(db, user, id)
    return ok({**(await opportunities.read_one(db, user, deal)), "totals": await _totals(db, user)})


async def _open_deal(db, user, id_, row_version) -> Opportunity:
    deal = await opportunities.fetch(db, user, id_, lock=True)
    expect_version(deal, row_version, None)
    if deal.status != "OPEN":
        raise conflict("INVALID_STATE", "This deal is already closed")
    return deal


class WinRequest(Versioned):
    pass


@deals_router.post("/{id}/win")
async def win(id: uuid.UUID, payload: WinRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-OPP-006, BR-OPP-02."""
    deal = await _open_deal(db, user, id, payload.row_version)
    quote = await pipeline.accepted_quote(db, deal)
    if quote is None:
        raise conflict("INVALID_STATE", "A deal is won only with an accepted current quote for the same account")
    deal.status, deal.completed_at, deal.completed_by = "WON", utc_now(), user.id
    sent = await pipeline.hand_off(db, deal, quote)
    await _flush(db)
    await audit.record(db, user, "win", "opportunities", deal.id, {"status": "OPEN"}, {"status": "WON", "quote_id": str(quote.id), "handoffs": sent})
    await commit(db)
    return ok(await opportunities.read_one(db, user, deal))


async def _close_lost(db: AsyncSession, user: CurrentUser, deal: Opportunity, reason: str) -> None:
    deal.status, deal.completed_at, deal.completed_by = "LOST", utc_now(), user.id
    await _flush(db)
    await audit.record(db, user, "lose", "opportunities", deal.id, {"status": "OPEN"}, {"status": "LOST"}, reason)


class LoseRequest(Versioned):
    reason: Text255
    competitor: Text255 = "Unknown"


@deals_router.post("/{id}/lose")
async def lose(id: uuid.UUID, payload: LoseRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-OPP-007, FR-040: closes the deal and records why."""
    deal = await _open_deal(db, user, id, payload.row_version)
    db.add(Loss(opportunity_id=deal.id, reason=payload.reason, competitor=payload.competitor))
    await _close_lost(db, user, deal, payload.reason)
    await commit(db)
    return ok(await opportunities.read_one(db, user, deal))


# ------------------------------------------------------------------ stage events (API-OPP-014 to 015)
def in_deal(model):
    return lambda stmt, user: stmt.where(model.opportunity_id.in_(visible_deals(user)))


async def _numbers(db, rows):
    return await names(db, Opportunity.id, Opportunity.doc_no, {r.opportunity_id for r in rows})


async def _event_names(db, user, rows):
    numbers, labels = await _numbers(db, rows), await names(db, Stage.id, Stage.label, {r.stage_id for r in rows})
    return [{"opportunity_no": numbers.get(r.opportunity_id), "stage_label": labels.get(r.stage_id)} for r in rows]


stage_events = Resource(
    path="stage-events", model=StageEvent, module="opp", label="Stage event", api="API-OPP-014–015", versioned=False,
    fields=("opportunity_id", "stage_id", "entered"), filters={"opportunity_id": StageEvent.opportunity_id, "stage_id": StageEvent.stage_id},
    sorts=("entered",), default_sort="-entered", scope=in_deal(StageEvent), enrich=_event_names,
)


# ------------------------------------------------------------------ losses (API-OPP-016 to 020)
class LossCreate(Body):
    opportunity_id: uuid.UUID
    reason: Text255
    competitor: Text255


class LossUpdate(Versioned):
    reason: Optional[Text255] = None
    competitor: Optional[Text255] = None


async def _new_loss(db, user, values):
    """A loss record and a lost deal always go together, whichever endpoint is used."""
    stmt = scope_deals(select(Opportunity).where(Opportunity.id == values["opportunity_id"]), user).with_for_update()
    deal = (await db.execute(stmt)).scalar_one_or_none()
    if deal is None:
        raise field_error("opportunity_id", "Opportunity not found in your scope", "INVALID_REFERENCE")
    if deal.status != "OPEN":
        raise conflict("INVALID_STATE", "This deal is already closed")
    await _close_lost(db, user, deal, values["reason"])


async def _loss_names(db, user, rows):
    numbers = await _numbers(db, rows)
    return [{"opportunity_no": numbers.get(r.opportunity_id)} for r in rows]


losses = Resource(
    path="losses", model=Loss, module="opp", label="Loss", api="API-OPP-016–020", fields=("opportunity_id", "reason", "competitor"),
    search=(Loss.reason, Loss.competitor), filters={"opportunity_id": Loss.opportunity_id}, sorts=("competitor",),
    create=LossCreate, update=LossUpdate, scope=in_deal(Loss), before_create=_new_loss, enrich=_loss_names,
)

# ------------------------------------------------------------------ stakeholders (API-OPP-021 to 025)
Influence = Literal["DECISION_MAKER", "APPROVER", "INFLUENCER", "USER", "BLOCKER"]


class StakeholderCreate(Body):
    opportunity_id: uuid.UUID
    contact_id: uuid.UUID
    influence: Influence


class StakeholderUpdate(Versioned):
    influence: Optional[Influence] = None


async def _new_stakeholder(db, user, values):
    if (await db.execute(visible_deals(user).where(Opportunity.id == values["opportunity_id"]))).scalar_one_or_none() is None:
        raise field_error("opportunity_id", "Opportunity not found in your scope", "INVALID_REFERENCE")
    values["contact_id"] = (await require_contact(db, user, values["contact_id"])).id


async def _stakeholder_names(db, user, rows):
    numbers, people = await _numbers(db, rows), await names(db, Contact.id, Contact.full_name, {r.contact_id for r in rows})
    return [{"opportunity_no": numbers.get(r.opportunity_id), "contact_name": people.get(r.contact_id)} for r in rows]


stakeholders = Resource(
    path="stakeholders", model=Stakeholder, module="opp", label="Stakeholder", api="API-OPP-021–025",
    fields=("opportunity_id", "contact_id", "influence"), sorts=("influence",),
    filters={"opportunity_id": Stakeholder.opportunity_id, "contact_id": through_merge(Stakeholder.contact_id), "influence": Stakeholder.influence},
    create=StakeholderCreate, update=StakeholderUpdate, scope=in_deal(Stakeholder), before_create=_new_stakeholder, enrich=_stakeholder_names,
    duplicate=("DUPLICATE_STAKEHOLDER", "This contact already has this role in the deal"),
)

routers = [
    build_router(opportunities, deals_router), build_router(stages), build_router(stage_events), build_router(losses), build_router(stakeholders),
]
