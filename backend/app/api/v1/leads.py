"""M03 Leads: leads, sources, routing rules, qualifications and conversions."""
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.api.v1._sales import assignees, choices, own_documents, require_assignee, require_contact, visible_people
from app.api.v1.accounts import _require_account
from app.core.crypto import blind_index, mask_address
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error, unprocessable
from app.models.access import Branch, User
from app.models.accounts import Account, Channel, Contact
from app.models.base import utc_now
from app.models.sales import Conversion, Lead, Opportunity, Qualification, RoutingRule, Source, Stage
from app.services import addresses, audit, contacts as contact_service, routing
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, expect_version, ok, plain
from app.services.idempotency import IdempotentRoute
from app.services.lookup import eligible_sellers, names, user_names
from app.services.numbering import local_today, next_number

Notes = Annotated[str, Field(max_length=2000)]
Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=4)]
Currency = Literal["USD", "KHR"]
scope_leads = own_documents(Lead)
IN_PROGRESS = ("NEW", "QUALIFIED")


# ------------------------------------------------------------------ sources (API-LEA-009 to 013)
class SourceCreate(Body):
    source_code: Text255
    label: Text255
    active: bool = True


class SourceUpdate(Versioned):
    label: Optional[Text255] = None
    active: Optional[bool] = None


sources = Resource(
    path="sources", model=Source, module="lea", label="Source", api="API-LEA-009–013", fields=("source_code", "label", "active"),
    search=(Source.source_code, Source.label), filters={"active": Source.active}, sorts=("source_code", "label"), default_sort="source_code",
    create=SourceCreate, update=SourceUpdate, duplicate=("DUPLICATE_SOURCE_CODE", "This source code already exists"),
)


async def _source(db: AsyncSession, source_id: uuid.UUID) -> Source:
    source = (await db.execute(select(Source).where(Source.id == source_id))).scalar_one_or_none()
    if source is None:
        raise field_error("source_id", "Source not found in this workspace", "INVALID_REFERENCE")
    return source


async def _open_source(db: AsyncSession, source_id: uuid.UUID) -> None:
    """FR-030, VR-07: a retired source takes no new leads."""
    if not (await _source(db, source_id)).active:
        raise field_error("source_id", "This source is retired and takes no new leads", "INACTIVE_SOURCE")


# ------------------------------------------------------------------ routing rules (API-LEA-014 to 018)
class RuleCreate(Body):
    source_id: uuid.UUID
    branch_id: uuid.UUID
    priority: Annotated[int, Field(ge=1, le=1_000_000)]


class RuleUpdate(Versioned):
    branch_id: Optional[uuid.UUID] = None
    priority: Optional[Annotated[int, Field(ge=1, le=1_000_000)]] = None


async def _check_rule(db, user, values):
    if "source_id" in values:
        await _source(db, values["source_id"])
    if "branch_id" in values and (await db.execute(select(Branch.id).where(Branch.id == values["branch_id"], Branch.active))).scalar_one_or_none() is None:
        raise field_error("branch_id", "Choose an active branch", "INVALID_REFERENCE")


async def _edit_rule(db, user, row, changes):
    await _check_rule(db, user, changes)


async def _rule_names(db, user, rows):
    labels = await names(db, Source.id, Source.label, {r.source_id for r in rows})
    cities = await names(db, Branch.id, Branch.city, {r.branch_id for r in rows})
    return [{"source_label": labels.get(r.source_id), "branch_name": cities.get(r.branch_id)} for r in rows]


rules = Resource(
    path="routing-rules", model=RoutingRule, module="lea", label="Routing rule", api="API-LEA-014–018", fields=("source_id", "branch_id", "priority"),
    filters={"source_id": RoutingRule.source_id, "branch_id": RoutingRule.branch_id}, sorts=("priority",), default_sort="priority",
    create=RuleCreate, update=RuleUpdate, before_create=_check_rule, before_update=_edit_rule, enrich=_rule_names,
    duplicate=("DUPLICATE_PRIORITY", "This source already has a rule with this priority"),
)
rules_router = APIRouter(prefix="/routing-rules", tags=["Routing rule"], route_class=IdempotentRoute)


@rules_router.get("/branches")
async def rule_branches(q: str = "", user: CurrentUser = Depends(require_permission("lea", "view")), db: AsyncSession = Depends(get_db)):
    """Choices for the branch field. Branch administration itself stays with the administrator."""
    rows = (await db.execute(select(Branch).where(Branch.active).order_by(Branch.branch_code))).scalars()
    return ok([{"id": str(b.id), "branch_code": b.branch_code, "city": b.city} for b in rows if q.strip().lower() in f"{b.branch_code} {b.city}".lower()][:20])


@rules_router.get("/choose")
async def choose(source_id: uuid.UUID, user: CurrentUser = Depends(require_permission("lea", "view")), db: AsyncSession = Depends(get_db)):
    """FR-032: the rule a new lead from this source would follow, with the least busy seller of that branch."""
    rule = await routing.choose_rule(db, source_id)
    if rule is None:
        return ok(None)
    owner = await routing.suggest_owner(db, rule.branch_id)
    return ok({**(await rules.read_one(db, user, rule)), "owner_id": str(owner.id), "owner_name": owner.full_name})  # type: ignore[union-attr]


# ------------------------------------------------------------------ leads (API-LEA-001 to 008)
class LeadCreate(Body):
    source_id: uuid.UUID
    owner_id: uuid.UUID
    prospect_name: Text255
    channel_address: Text255
    score: Annotated[int, Field(ge=0, le=100)]
    country: Optional[Literal["KH"]] = None
    notes: Optional[Notes] = None


class LeadUpdate(Versioned):
    owner_id: Optional[uuid.UUID] = None
    prospect_name: Optional[Text255] = None
    channel_address: Optional[Text255] = None
    score: Optional[Annotated[int, Field(ge=0, le=100)]] = None
    country: Optional[Literal["KH"]] = None
    notes: Optional[Notes] = None


def _address(values: dict[str, Any]) -> None:
    """Capture keeps whatever the prospect left; only a recognised address makes the lead reachable (BR-LEA-02)."""
    country = values.pop("country", None)
    if "channel_address" not in values:
        return
    raw = values["channel_address"]
    values.update(original_input=raw, medium=None, address_hash=None)
    medium = "telegram" if raw.startswith("@") else "email" if "@" in raw else "phone"
    try:
        address = addresses.normalize(medium, raw, country)
    except addresses.AddressError:
        return
    values.update(channel_address=address, medium=medium, address_hash=blind_index(addresses.index_form(medium, address)))


async def _new_lead(db, user, values):
    await _open_source(db, values["source_id"])
    await require_assignee(db, assignees(user, any_branch=True), values["owner_id"])
    _address(values)
    branch = await routing.branch_for(db, values["source_id"], values["owner_id"], user.branch_id)
    values.update(branch_id=branch.id, doc_no=await next_number(db, "LEA", branch), doc_date=local_today(), status="NEW")


async def _edit_lead(db, user, row, changes):
    if row.status not in IN_PROGRESS:
        raise conflict("INVALID_STATE", "This lead is closed and can no longer be edited")
    if changes.get("owner_id", row.owner_id) != row.owner_id:
        await require_assignee(db, assignees(user, any_branch=True), changes["owner_id"])
        changes["branch_id"] = (await routing.branch_for(db, row.source_id, changes["owner_id"], user.branch_id)).id
    _address(changes)
    if row.status == "QUALIFIED" and "medium" in changes and changes["medium"] is None:
        raise field_error("channel_address", "A qualified lead needs a reachable email, phone or Telegram address")


async def _lead_names(db, user, rows):
    labels = await names(db, Source.id, Source.label, {r.source_id for r in rows})
    owners = await user_names(db, {r.owner_id for r in rows})
    return [
        {
            "source_label": labels.get(r.source_id), "owner_name": owners.get(r.owner_id), "channel_address": mask_address(r.channel_address),
            "reachable": r.medium is not None,
        }
        for r in rows
    ]


async def _matching_contact(db: AsyncSession, user: CurrentUser, lead: Lead) -> Optional[Contact]:
    """WF-01 step 1: the visible contact who owns the lead's address, verified addresses first."""
    if lead.address_hash is None:
        return None
    stmt = (
        select(Contact).join(Channel, Channel.contact_id == Contact.id)
        .where(Channel.address_hash == lead.address_hash, Channel.verified, Contact.id.in_(visible_people(user))).order_by(Contact.created_at, Contact.id).limit(1)
    )
    found = (await db.execute(stmt)).scalar_one_or_none()
    return await contact_service.resolve(db, found) if found else None


async def _conversion_of(db: AsyncSession, lead_id: uuid.UUID) -> Optional[Conversion]:
    return (await db.execute(select(Conversion).where(Conversion.lead_id == lead_id))).scalar_one_or_none()


async def _lead_detail(db, user, row, data):
    q = (await db.execute(select(Qualification).where(Qualification.lead_id == row.id))).scalar_one_or_none()
    data["qualification"] = {"id": str(q.id), "need": q.need, "budget": plain(q.budget), "currency": q.currency} if q else None
    done = await _conversion_of(db, row.id)
    data["conversion"] = (await conversions.read(db, user, [done]))[0] if done else None
    data["matched_contact"] = None
    if row.status in IN_PROGRESS and (match := await _matching_contact(db, user, row)):
        account = (await names(db, Account.id, Account.legal_name, [match.account_id])).get(match.account_id)
        data["matched_contact"] = {"id": str(match.id), "full_name": match.full_name, "account_id": str(match.account_id), "account_name": account}


leads = Resource(
    path="leads", model=Lead, module="lea", label="Lead", api="API-LEA-001–008",
    fields=("doc_no", "doc_date", "status", "source_id", "owner_id", "branch_id", "prospect_name", "channel_address", "medium", "score", "notes", "cancel_reason"),
    search=(Lead.doc_no, Lead.prospect_name), filters={"status": Lead.status, "source_id": Lead.source_id, "owner_id": Lead.owner_id},
    sorts=("doc_no", "doc_date", "prospect_name", "score", "status"), create=LeadCreate, update=LeadUpdate, scope=scope_leads,
    before_create=_new_lead, before_update=_edit_lead, enrich=_lead_names, detail=_lead_detail,
)
leads_router = APIRouter(prefix="/leads", tags=["Lead"], route_class=IdempotentRoute)
can_act = require_permission("lea", "update")


@leads_router.get("/owners")
async def lead_owners(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the owner field; a routing rule may point a manager to another branch."""
    return await choices(db, assignees(user, any_branch=True), q)


@leads_router.post("/{id}/reveal")
async def reveal_address(id: uuid.UUID, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """Clear address for the people working on the lead; every use is logged, as for channels."""
    lead = await leads.fetch(db, user, id)
    await audit.record(db, user, "reveal", "leads", lead.id)
    await db.commit()
    return ok({"address": lead.channel_address, "original_input": lead.original_input})


class QualifyRequest(Versioned):
    """Needs already recorded under /qualifications may be left out."""

    need: Optional[Text255] = None
    budget: Optional[Money] = None
    currency: Optional[Currency] = None


@leads_router.post("/{id}/qualify")
async def qualify(id: uuid.UUID, payload: QualifyRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-LEA-006, BR-LEA-02."""
    lead = await leads.fetch(db, user, id, lock=True)
    expect_version(lead, payload.row_version, None)
    if lead.status != "NEW":
        raise conflict("INVALID_STATE", "Only a new lead can be qualified")
    record = (await db.execute(select(Qualification).where(Qualification.lead_id == lead.id))).scalar_one_or_none()
    missing = []
    if not (payload.need or record):
        missing.append(("need", "Record what the prospect needs"))
    if lead.medium is None:
        missing.append(("channel_address", "Record a reachable email, phone or Telegram address"))
    if (await db.execute(eligible_sellers().where(User.id == lead.owner_id))).scalar_one_or_none() is None:
        missing.append(("owner_id", "Assign an active sales representative"))
    if missing:
        details = [{"field": f, "message_en": m} for f, m in missing]
        raise unprocessable("QUALIFICATION_INCOMPLETE", "Missing: " + "; ".join(m for _, m in missing), details=details)
    given = payload.model_dump(exclude_none=True, exclude={"row_version"})
    if record is None:
        record = Qualification(**{"budget": Decimal(0), "currency": "USD", "lead_id": lead.id, **given})
        db.add(record)
    else:
        for name, value in given.items():
            setattr(record, name, value)
    lead.status, lead.approved_at, lead.approved_by = "QUALIFIED", utc_now(), user.id
    after = {"status": "QUALIFIED", "need": record.need, "budget": plain(record.budget), "currency": record.currency}
    await _flush(db)
    await audit.record(db, user, "qualify", "leads", lead.id, {"status": "NEW"}, after)
    await commit(db)
    return ok(await leads.read_one(db, user, lead))


async def _flush(db: AsyncSession) -> None:
    try:
        await db.flush()
    except (IntegrityError, StaleDataError):
        raise conflict("STALE_VERSION", "This record was changed by someone else. Reload it and review before saving.")


class DisqualifyRequest(Versioned):
    reason: Text255


@leads_router.post("/{id}/disqualify")
async def disqualify(id: uuid.UUID, payload: DisqualifyRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-LEA-007. Appendix H: only a new lead can be disqualified."""
    lead = await leads.fetch(db, user, id, lock=True)
    expect_version(lead, payload.row_version, None)
    if lead.status != "NEW":
        raise conflict("INVALID_STATE", "Only a new lead can be disqualified")
    lead.status, lead.cancel_reason, lead.cancelled_at, lead.cancelled_by = "DISQUALIFIED", payload.reason, utc_now(), user.id
    await _flush(db)
    await audit.record(db, user, "disqualify", "leads", lead.id, {"status": "NEW"}, {"status": "DISQUALIFIED"}, payload.reason)
    await commit(db)
    return ok(await leads.read_one(db, user, lead))


class ConvertRequest(Versioned):
    """Left out: the contact is the one matching the lead's address, the amount is the qualified budget,
    and the probability is the stage's default."""

    stage_id: uuid.UUID
    close_date: date
    contact_id: Optional[uuid.UUID] = None
    account_id: Optional[uuid.UUID] = None
    amount: Optional[Money] = None
    currency_code: Optional[Currency] = None
    probability: Optional[Annotated[int, Field(ge=0, le=100)]] = None


async def _converted(db: AsyncSession, user: CurrentUser, lead: Lead) -> Optional[dict[str, Any]]:
    done = await _conversion_of(db, lead.id)
    if done is None:
        return None
    ids = {"conversion_id": str(done.id), "opportunity_id": str(done.opportunity_id), "contact_id": str(done.contact_id)}
    return ok({**(await leads.read_one(db, user, lead)), **ids})


@leads_router.post("/{id}/convert")
async def convert(id: uuid.UUID, payload: ConvertRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-LEA-005, BR-LEA-01, FR-036: one conversion per lead. A repeat returns the first result."""
    lead = await leads.fetch(db, user, id, lock=True)
    if lead.status == "CONVERTED":
        return await _converted(db, user, lead)
    expect_version(lead, payload.row_version, None)
    if lead.status != "QUALIFIED":
        raise conflict("INVALID_STATE", "Qualify the lead before converting it")
    if payload.contact_id:
        contact = await require_contact(db, user, payload.contact_id)
    elif (contact := await _matching_contact(db, user, lead)) is None:  # type: ignore[assignment]
        raise field_error("contact_id", "No verified contact has this address. Choose the contact.", "CONTACT_REQUIRED")
    if payload.account_id not in (None, contact.account_id):
        raise field_error("account_id", "The contact belongs to another account", "INVALID_REFERENCE")
    await _require_account(db, user, contact.account_id)
    stage = (await db.execute(select(Stage).where(Stage.id == payload.stage_id))).scalar_one_or_none()
    if stage is None:
        raise field_error("stage_id", "Stage not found in this workspace", "INVALID_REFERENCE")
    need = (await db.execute(select(Qualification).where(Qualification.lead_id == lead.id))).scalar_one()
    if payload.amount is not None and payload.currency_code is None and need.currency != "USD":
        raise field_error("currency_code", "Choose the currency of the amount")
    amount, currency = (need.budget, need.currency) if payload.amount is None else (payload.amount, payload.currency_code or "USD")
    branch = (await db.execute(select(Branch).where(Branch.id == lead.branch_id))).scalar_one()
    try:
        deal = Opportunity(
            account_id=contact.account_id, contact_id=contact.id, owner_id=lead.owner_id, stage_id=stage.id, amount=amount, currency_code=currency,
            probability=stage.default_pct if payload.probability is None else payload.probability, close_date=payload.close_date, source_id=lead.source_id,
            branch_id=lead.branch_id, doc_no=await next_number(db, "OPP", branch), doc_date=local_today(), status="OPEN", notes=need.need,
        )
        db.add(deal)
        lead.status, lead.completed_at, lead.completed_by = "CONVERTED", utc_now(), user.id
        await db.flush()
        row = Conversion(lead_id=lead.id, opportunity_id=deal.id, contact_id=contact.id, branch_id=lead.branch_id)
        db.add(row)
        await db.flush()
        links = {"opportunity_id": str(deal.id), "account_id": str(contact.account_id), "contact_id": str(contact.id), "source_id": str(lead.source_id)}
        await audit.record(db, user, "create", "opportunities", deal.id, after={"lead_id": str(lead.id), "amount": plain(amount), "currency_code": currency})
        await audit.record(db, user, "convert", "leads", lead.id, {"status": "QUALIFIED"}, {"status": "CONVERTED", **links})
        await db.commit()
    except (IntegrityError, StaleDataError):
        # Another request converted this lead first; answer with its result.
        await db.rollback()
        lead = await leads.fetch(db, user, id, lock=True)
        if (result := await _converted(db, user, lead)) is None:
            raise conflict("STALE_VERSION", "This record was changed by someone else. Reload it and review before saving.")
        return result
    return await _converted(db, user, lead)


# ------------------------------------------------------------------ qualifications (API-LEA-019 to 023)
def _visible_leads(user):
    return scope_leads(select(Lead.id), user)


class QualificationCreate(Body):
    lead_id: uuid.UUID
    need: Text255
    budget: Money
    currency: Currency


class QualificationUpdate(Versioned):
    need: Optional[Text255] = None
    budget: Optional[Money] = None
    currency: Optional[Currency] = None


async def _lead_in_progress(db, lead_id, stmt):
    status = (await db.execute(stmt.with_only_columns(Lead.status).where(Lead.id == lead_id))).scalar_one_or_none()
    if status is None:
        raise field_error("lead_id", "Lead not found in your scope", "INVALID_REFERENCE")
    if status not in IN_PROGRESS:
        raise conflict("INVALID_STATE", "This lead is closed; its qualification can no longer change")


async def _new_qualification(db, user, values):
    await _lead_in_progress(db, values["lead_id"], _visible_leads(user))


async def _edit_qualification(db, user, row, changes):
    await _lead_in_progress(db, row.lead_id, _visible_leads(user))


async def _qualification_names(db, user, rows):
    found = {r.id: r for r in (await db.execute(select(Lead).where(Lead.id.in_({r.lead_id for r in rows})))).scalars()}
    return [{"lead_no": found[r.lead_id].doc_no, "prospect_name": found[r.lead_id].prospect_name, "lead_status": found[r.lead_id].status} for r in rows]


qualifications = Resource(
    path="qualifications", model=Qualification, module="lea", label="Qualification", api="API-LEA-019–023",
    fields=("lead_id", "need", "budget", "currency"), search=(Qualification.need,),
    filters={"lead_id": Qualification.lead_id, "currency": Qualification.currency}, sorts=("budget",),
    create=QualificationCreate, update=QualificationUpdate, scope=lambda stmt, user: stmt.where(Qualification.lead_id.in_(_visible_leads(user))),
    before_create=_new_qualification, before_update=_edit_qualification, enrich=_qualification_names,
    duplicate=("DUPLICATE_QUALIFICATION", "This lead already has a qualification; edit it instead"),
)


# ------------------------------------------------------------------ conversions (API-LEA-024 to 025)
async def _conversion_names(db, user, rows):
    found = {r.id: r for r in (await db.execute(select(Lead).where(Lead.id.in_({r.lead_id for r in rows})))).scalars()}
    labels = await names(db, Source.id, Source.label, {r.source_id for r in found.values()})
    deals = await names(db, Opportunity.id, Opportunity.doc_no, {r.opportunity_id for r in rows})
    people = await names(db, Contact.id, Contact.full_name, {r.contact_id for r in rows})
    return [
        {
            "lead_no": found[r.lead_id].doc_no, "source_label": labels.get(found[r.lead_id].source_id),
            "opportunity_no": deals.get(r.opportunity_id), "contact_name": people.get(r.contact_id),
        }
        for r in rows
    ]


conversions = Resource(
    path="conversions", model=Conversion, module="lea", label="Conversion", api="API-LEA-024–025", versioned=False,
    fields=("lead_id", "opportunity_id", "contact_id"), scope=lambda stmt, user: stmt.where(Conversion.lead_id.in_(_visible_leads(user))),
    filters={"lead_id": Conversion.lead_id, "opportunity_id": Conversion.opportunity_id, "contact_id": Conversion.contact_id}, enrich=_conversion_names,
)

routers = [
    build_router(leads, leads_router), build_router(sources), build_router(rules, rules_router), build_router(qualifications), build_router(conversions),
]
