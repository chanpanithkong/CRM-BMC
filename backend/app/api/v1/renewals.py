"""M10 Renewals: agreements, milestones, renewals, surveys and handoffs."""
import uuid
from datetime import date, timedelta
from typing import Annotated, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1._sales import assignees, choices, require_assignee
from app.api.v1.leads import Money, Notes, _flush
from app.api.v1.pipeline import visible_deals
from app.core import rbac
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error, unprocessable
from app.models.accounts import Account
from app.models.base import utc_now
from app.models.renewals import Agreement, AgreementMilestone, Handoff, Renewal, Survey
from app.models.sales import Opportunity
from app.models.support import Case, Queue
from app.services import audit, renewals as service, support
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, expect_version, linked, ok
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names
from app.services.numbering import local_today, next_number

can_view, can_act = require_permission("ren", "view"), require_permission("ren", "update")
KEEPERS = (rbac.SELLER, rbac.MANAGER)


# ------------------------------------------------------------------ record scope: the agreement belongs to its deal
def scope_agreements(stmt, user):
    return stmt.where(Agreement.opportunity_id.in_(visible_deals(user)))


def visible_agreements(user):
    return scope_agreements(select(Agreement.id), user)


def in_agreement(model):
    return lambda stmt, user: stmt.where(model.agreement_id.in_(visible_agreements(user)))


async def _agreement(db: AsyncSession, user: CurrentUser, agreement_id: uuid.UUID) -> Agreement:
    row = (await db.execute(scope_agreements(select(Agreement).where(Agreement.id == agreement_id), user))).scalar_one_or_none()
    if row is None:
        raise field_error("agreement_id", "Agreement not found in your scope", "INVALID_REFERENCE")
    return row


async def _numbers(db, rows):
    return await names(db, Agreement.id, Agreement.doc_no, {r.agreement_id for r in rows})


# ------------------------------------------------------------------ agreements (API-REN-001 to 007)
class AgreementCreate(Body):
    opportunity_id: uuid.UUID
    starts: date
    ends: date
    annual_amount: Money
    notes: Optional[Notes] = None


class AgreementUpdate(Versioned):
    starts: Optional[date] = None
    ends: Optional[date] = None
    annual_amount: Optional[Money] = None
    notes: Optional[Notes] = None


def _dates(starts: date, ends: date) -> None:
    if ends < starts:
        raise field_error("ends", "The end date is before the start date")


async def _new_agreement(db, user, values):
    """FR-112: the annual amount is stored here and never derived from the deal's forecast."""
    stmt = select(Opportunity).where(Opportunity.id == values["opportunity_id"], Opportunity.id.in_(visible_deals(user)))
    deal = (await db.execute(stmt)).scalar_one_or_none()
    if deal is None:
        raise field_error("opportunity_id", "Deal not found in your scope", "INVALID_REFERENCE")
    if deal.status == "LOST":
        raise field_error("opportunity_id", "This deal was lost", "INVALID_REFERENCE")
    _dates(values["starts"], values["ends"])
    values.update(
        branch_id=user.branch_id, doc_no=await next_number(db, "AGR", user.branch), doc_date=local_today(), status="DRAFT", currency_code=deal.currency_code,
    )


async def _edit_agreement(db, user, row, changes):
    if row.status != "DRAFT" and set(changes) - {"notes"}:
        raise conflict("INVALID_STATE", "Only a draft agreement can be edited")
    _dates(changes.get("starts", row.starts), changes.get("ends", row.ends))


async def _agreement_names(db, user, rows):
    deals = {d.id: d for d in (await db.execute(select(Opportunity).where(Opportunity.id.in_({r.opportunity_id for r in rows})))).scalars()}
    accounts = await names(db, Account.id, Account.legal_name, {d.account_id for d in deals.values()})
    owners = await user_names(db, {d.owner_id for d in deals.values()})
    today = local_today()
    return [
        {
            "opportunity_no": deals[r.opportunity_id].doc_no, "opportunity_status": deals[r.opportunity_id].status, "account_id": str(deals[r.opportunity_id].account_id),
            "account_name": accounts.get(deals[r.opportunity_id].account_id), "owner_name": owners.get(deals[r.opportunity_id].owner_id),
            "days_left": (r.ends - today).days if r.status == "ACTIVE" else None,
        }
        for r in rows
    ]


async def _agreement_detail(db, user, row, data):
    handoff = (await db.execute(select(Handoff).where(Handoff.agreement_id == row.id))).scalar_one_or_none()
    renewal = await service.existing(db, row)
    notice = await service.notice_date(db, row)
    data.update(
        handoff=(await handoffs.read(db, user, [handoff]))[0] if handoff else None, renewal=(await renewals.read(db, user, [renewal]))[0] if renewal else None,
        notice_date=notice.isoformat(), can_renew=row.status != "DRAFT" and renewal is None and notice <= local_today(),
    )


def _ending(raw: str):
    if raw != "true":
        raise field_error("filter", f"'{raw}' is not a valid value for ending")
    return and_(Agreement.status == "ACTIVE", Agreement.ends <= local_today() + timedelta(days=30))


agreements = Resource(
    path="agreements", model=Agreement, module="ren", label="Agreement", api="API-REN-001–007",
    fields=("doc_no", "doc_date", "status", "opportunity_id", "branch_id", "starts", "ends", "annual_amount", "currency_code", "notes"),
    search=(
        Agreement.doc_no, Agreement.notes,
        linked(Agreement.opportunity_id, select(Opportunity.id).join(Account, Account.id == Opportunity.account_id), Account.legal_name),
    ),
    filters={"ending": _ending, "status": Agreement.status, "opportunity_id": Agreement.opportunity_id, "currency_code": Agreement.currency_code},
    sorts=("doc_no", "doc_date", "starts", "ends", "annual_amount", "status"), create=AgreementCreate, update=AgreementUpdate, scope=scope_agreements,
    before_create=_new_agreement, before_update=_edit_agreement, enrich=_agreement_names, detail=_agreement_detail,
    duplicate=("DUPLICATE_AGREEMENT", "This deal already has an agreement"),
)
agreements_router = APIRouter(prefix="/agreements", tags=["Agreement"], route_class=IdempotentRoute)


@agreements_router.get("/queues")
async def onboarding_queues(user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Queues of this branch whose owner can take the onboarding. Sellers cannot open Support, so they choose here."""
    able = support.agents(user.branch_id).with_only_columns(support.User.id)
    stmt = select(Queue).where(Queue.branch_id == user.branch_id, Queue.owner_id.in_(able)).order_by(Queue.label)
    rows = (await db.execute(stmt)).scalars().all()
    owners = await user_names(db, {q.owner_id for q in rows})
    return ok([{"id": str(q.id), "label": q.label, "owner_name": owners.get(q.owner_id)} for q in rows])


class ActivateRequest(Versioned):
    queue_id: uuid.UUID


@agreements_router.post("/{id}/activate")
async def activate(id: uuid.UUID, payload: ActivateRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-REN-006, BR-REN-02: start the agreement and pass the onboarding to a support agent."""
    row = await agreements.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.status != "DRAFT":
        raise conflict("INVALID_STATE", "This agreement is already active")
    deal = (await db.execute(select(Opportunity).where(Opportunity.id == row.opportunity_id))).scalar_one()
    if deal.status != "WON":
        raise conflict("DEAL_NOT_WON", "The deal must be won first")
    if row.ends < row.starts or row.ends < local_today():
        raise unprocessable("INVALID_DATES", "The agreement has already ended. Correct the dates first.")
    queue = (await db.execute(select(Queue).where(Queue.id == payload.queue_id, Queue.branch_id == user.branch_id))).scalar_one_or_none()
    if queue is None:
        raise field_error("queue_id", "Queue not found in your scope", "INVALID_REFERENCE")
    agent_id = await support.available_owner(db, queue)
    if agent_id is None:
        raise field_error("queue_id", "The owner of this queue cannot take work now", "INELIGIBLE_OWNER")
    contact_id = await service.live_contact(db, deal)
    if contact_id is None:
        raise conflict("INVALID_STATE", "The account has no contact for the onboarding")
    case = await support.open_case(db, queue, contact_id, "NORMAL", f"Onboarding for {row.doc_no}", announce=False)
    row.status, row.approved_at, row.approved_by = "ACTIVE", utc_now(), user.id
    db.add(Handoff(agreement_id=row.id, agent_id=agent_id, case_id=case.id))
    await _flush(db)
    await audit.record(db, user, "activate", "agreements", row.id, {"status": "DRAFT"}, {"status": "ACTIVE", "case_id": str(case.id), "agent_id": str(agent_id)})
    await commit(db)
    return ok(await agreements.read_one(db, user, row))


class RenewRequest(Versioned):
    pass


@agreements_router.post("/{id}/renew")
async def renew(id: uuid.UUID, payload: RenewRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-REN-005, BR-REN-01: what the daily job does by itself. A second request returns the same deal."""
    row = await agreements.fetch(db, user, id, lock=True)
    if await service.existing(db, row):
        return ok(await agreements.read_one(db, user, row))
    expect_version(row, payload.row_version, None)
    if row.status == "DRAFT":
        raise conflict("INVALID_STATE", "Activate the agreement first")
    if local_today() < await service.notice_date(db, row):
        raise conflict("TOO_EARLY", "The renewal notice period has not started yet")
    if await service.renew(db, row, user) is None:
        raise conflict("NO_OWNER", "No active seller or contact is left for this account. Assign one first.")
    await commit(db)
    return ok(await agreements.read_one(db, user, row))


# ------------------------------------------------------------------ milestones (API-REN-008 to 012)
class MilestoneCreate(Body):
    agreement_id: uuid.UUID
    due_on: date
    owner_id: uuid.UUID
    label: Optional[Text255] = None


class MilestoneUpdate(Versioned):
    due_on: Optional[date] = None
    owner_id: Optional[uuid.UUID] = None
    label: Optional[Text255] = None


async def _new_milestone(db, user, values):
    await _agreement(db, user, values["agreement_id"])
    await require_assignee(db, assignees(user, KEEPERS), values["owner_id"])


async def _edit_milestone(db, user, row, changes):
    moved = changes.get("owner_id", row.owner_id) != row.owner_id
    if moved:
        await require_assignee(db, assignees(user, KEEPERS), changes["owner_id"])
    if moved or changes.get("due_on", row.due_on) != row.due_on:
        row.notified_at = None  # the new date or the new owner is announced again


async def _milestone_names(db, user, rows):
    numbers, owners = await _numbers(db, rows), await user_names(db, {r.owner_id for r in rows})
    return [{"agreement_no": numbers.get(r.agreement_id), "owner_name": owners.get(r.owner_id)} for r in rows]


milestones = Resource(
    path="milestones", model=AgreementMilestone, module="ren", label="Milestone", api="API-REN-008–012", fields=("agreement_id", "label", "due_on", "owner_id", "notified_at"),
    search=(AgreementMilestone.label,), filters={"agreement_id": AgreementMilestone.agreement_id, "owner_id": AgreementMilestone.owner_id}, sorts=("due_on",), default_sort="due_on",
    create=MilestoneCreate, update=MilestoneUpdate, before_create=_new_milestone, before_update=_edit_milestone, enrich=_milestone_names,
    scope=lambda stmt, user: stmt.where(or_(AgreementMilestone.agreement_id.in_(visible_agreements(user)), AgreementMilestone.owner_id == user.id)),
)
milestones_router = APIRouter(prefix="/milestones", tags=["Milestone"], route_class=IdempotentRoute)


@milestones_router.get("/owners")
async def milestone_owners(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the owner field."""
    return await choices(db, assignees(user, KEEPERS), q)


# ------------------------------------------------------------------ renewals (API-REN-013 to 015)
async def _renewal_names(db, user, rows):
    numbers = await _numbers(db, rows)
    deals = {d.id: d for d in (await db.execute(select(Opportunity).where(Opportunity.id.in_({r.opportunity_id for r in rows})))).scalars()}
    return [{"agreement_no": numbers.get(r.agreement_id), "opportunity_no": deals[r.opportunity_id].doc_no, "opportunity_status": deals[r.opportunity_id].status} for r in rows]


renewals = Resource(
    path="renewals", model=Renewal, module="ren", label="Renewal", api="API-REN-013–015", fields=("agreement_id", "opportunity_id", "cycle"),
    filters={"agreement_id": Renewal.agreement_id, "opportunity_id": Renewal.opportunity_id}, sorts=("cycle",), default_sort="-cycle",
    scope=lambda stmt, user: stmt.where(or_(Renewal.agreement_id.in_(visible_agreements(user)), Renewal.opportunity_id.in_(visible_deals(user)))), enrich=_renewal_names,
)


# ------------------------------------------------------------------ surveys (API-REN-016 to 020)
Rating = Annotated[int, Field(ge=1, le=5)]  # FR-118


class SurveyCreate(Body):
    agreement_id: uuid.UUID
    rating: Rating
    comment: Text255


class SurveyUpdate(Versioned):
    rating: Optional[Rating] = None
    comment: Optional[Text255] = None


async def _new_survey(db, user, values):
    if (await _agreement(db, user, values["agreement_id"])).status == "DRAFT":
        raise conflict("INVALID_STATE", "Activate the agreement first")


async def _survey_names(db, user, rows):
    numbers = await _numbers(db, rows)
    return [{"agreement_no": numbers.get(r.agreement_id)} for r in rows]


surveys = Resource(
    path="surveys", model=Survey, module="ren", label="Survey", api="API-REN-016–020", fields=("agreement_id", "rating", "comment"), search=(Survey.comment,),
    filters={"agreement_id": Survey.agreement_id, "rating": Survey.rating}, sorts=("rating",), create=SurveyCreate, update=SurveyUpdate, scope=in_agreement(Survey),
    before_create=_new_survey, enrich=_survey_names,
)


# ------------------------------------------------------------------ handoffs (API-REN-021 to 023); acknowledged on the case, see support
async def _handoff_names(db, user, rows):
    numbers, agents = await _numbers(db, rows), await user_names(db, {r.agent_id for r in rows})
    cases = await names(db, Case.id, Case.doc_no, {r.case_id for r in rows})
    return [{"agreement_no": numbers.get(r.agreement_id), "agent_name": agents.get(r.agent_id), "case_no": cases.get(r.case_id)} for r in rows]


handoffs = Resource(
    path="handoffs", model=Handoff, module="ren", label="Handoff", api="API-REN-021–023", fields=("agreement_id", "agent_id", "case_id", "acknowledged", "acknowledged_at"),
    filters={"agreement_id": Handoff.agreement_id, "acknowledged": Handoff.acknowledged}, sorts=("acknowledged",), scope=in_agreement(Handoff), enrich=_handoff_names,
)

routers = [
    build_router(agreements, agreements_router), build_router(milestones, milestones_router), build_router(renewals), build_router(surveys), build_router(handoffs),
]
