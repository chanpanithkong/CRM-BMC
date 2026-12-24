"""M08 Campaigns: campaigns, segments, templates, recipients and responses, plus the public link to stop promotions."""
import uuid
from typing import Annotated, Literal, Optional, Union

from fastapi import APIRouter, Depends, Request
from pydantic import Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.leads import Currency, Money, Notes, _flush
from app.core import ratelimit
from app.core.crypto import mask_address
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error
from app.core.tenancy import set_tenant
from app.models.access import Tenant
from app.models.accounts import Account, Channel, Contact
from app.models.base import utc_now
from app.models.campaigns import DELIVERY_STATES, Campaign, Recipient, Response, Segment, Template
from app.models.privacy import Preference, Withdrawal
from app.services import audit, campaigns as service, messaging
from app.services.crud import Body, Resource, Text255, UtcDatetime, Versioned, build_router, commit, dump, expect_version, linked, ok
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names
from app.services.numbering import local_today, next_number

can_view, can_act, can_manage = (require_permission("mkt", a) for a in ("view", "update", "manage"))


def scope_campaigns(stmt, user):
    return stmt.where(Campaign.branch_id == user.branch_id)


def visible_campaigns(user):
    return scope_campaigns(select(Campaign.id), user)


# ------------------------------------------------------------------ segments (API-MKT-009 to 013)
CHOICES = {"preferred_language": ("en", "km"), "medium": ("email", "phone", "telegram"), "deal_status": ("OPEN", "WON", "LOST")}


class Rule(Body):
    """FR-090: anything outside these fields and comparisons is refused with 422."""

    field: Literal["province", "account_id", "preferred_language", "medium", "deal_status"]
    op: Literal["eq", "ne", "in"]
    value: Union[Text255, Annotated[list[Text255], Field(min_length=1, max_length=50)]]

    @model_validator(mode="after")
    def _fits(self):
        if isinstance(self.value, list) != (self.op == "in"):
            raise ValueError("Give a list for 'in' and one value for the other comparisons")
        given = self.value if isinstance(self.value, list) else [self.value]
        if self.field in CHOICES and not set(given) <= set(CHOICES[self.field]):
            raise ValueError(f"Choose from: {', '.join(CHOICES[self.field])}")
        if self.field == "account_id":
            for v in given:
                uuid.UUID(v)
        return self


class Filter(Body):
    """Every rule must hold. No rules means every contact who gave permission."""

    rules: Annotated[list[Rule], Field(max_length=10)]


class SegmentCreate(Body):
    label: Text255
    filter_json: Filter


class SegmentUpdate(Versioned):
    label: Optional[Text255] = None
    filter_json: Optional[Filter] = None


async def _check_segment(db, user, values):
    wanted = {uuid.UUID(v) for r in (values.get("filter_json") or {}).get("rules", []) if r["field"] == "account_id" for v in (r["value"] if isinstance(r["value"], list) else [r["value"]])}
    if wanted and len((await db.execute(select(Account.id).where(Account.id.in_(wanted)))).scalars().all()) < len(wanted):
        raise field_error("filter_json", "Account not found in your scope", "INVALID_REFERENCE")


async def _edit_segment(db, user, row, changes):
    await _check_segment(db, user, changes)


segments = Resource(
    path="segments", model=Segment, module="mkt", label="Segment", api="API-MKT-009–013", fields=("label", "filter_json"), search=(Segment.label,),
    sorts=("label",), default_sort="label", create=SegmentCreate, update=SegmentUpdate, before_create=_check_segment, before_update=_edit_segment,
    duplicate=("DUPLICATE_SEGMENT", "A segment with this name already exists"),
)
segments_router = APIRouter(prefix="/segments", tags=["Segment"], route_class=IdempotentRoute)


@segments_router.get("/{id}/preview")
async def preview(id: uuid.UUID, user: CurrentUser = Depends(can_view), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """How many people would be written to now, and a few of them with masked addresses (NFR-35)."""
    segment = await segments.fetch(db, user, id)
    counts, chosen = await service.audience(db, segment.filter_json)
    stmt = select(Channel, Contact.full_name).join(Contact, Contact.id == Channel.contact_id).where(Channel.id.in_([c for c, _ in chosen[:10]])).order_by(Contact.full_name)
    sample = [{"contact_name": name, "medium": c.medium, "address": mask_address(c.address)} for c, name in (await db.execute(stmt)).all()]
    return ok({**counts, "sample": sample})


# ------------------------------------------------------------------ templates (API-MKT-014 to 018)
class TemplateCreate(Body):
    locale: Literal["en", "km"]
    subject: Text255
    body: Text255

    @field_validator("subject")
    @classmethod
    def _single_line(cls, v):
        if v is not None and ("\n" in v or "\r" in v):
            raise ValueError("Write the subject on one line")
        return v


class TemplateUpdate(Versioned):
    locale: Optional[Literal["en", "km"]] = None
    subject: Optional[Text255] = None
    body: Optional[Text255] = None

    _single_line = field_validator("subject")(TemplateCreate._single_line.__func__)  # type: ignore[attr-defined]


async def _template_state(db, user, rows):
    return [{"unresolved": bad, "ready": not bad} for bad in (service.unresolved(r.subject, r.body) for r in rows)]


templates = Resource(
    path="templates", model=Template, module="mkt", label="Template", api="API-MKT-014–018", fields=("locale", "subject", "body"),
    search=(Template.subject, Template.body), filters={"locale": Template.locale}, sorts=("subject", "locale"), default_sort="subject",
    create=TemplateCreate, update=TemplateUpdate, enrich=_template_state,
)


# ------------------------------------------------------------------ campaigns (API-MKT-001 to 008)
class CampaignCreate(Body):
    segment_id: uuid.UUID
    template_id: uuid.UUID
    launch_at: UtcDatetime
    budget: Money
    currency_code: Currency = "USD"
    notes: Optional[Notes] = None


class CampaignUpdate(Versioned):
    segment_id: Optional[uuid.UUID] = None
    template_id: Optional[uuid.UUID] = None
    launch_at: Optional[UtcDatetime] = None
    budget: Optional[Money] = None
    currency_code: Optional[Currency] = None
    notes: Optional[Notes] = None


def _not_past(launch_at) -> None:
    if launch_at <= utc_now():
        raise field_error("launch_at", "Choose a time in the future")


async def _references(db, values):
    for name, model, label in (("segment_id", Segment, "Segment"), ("template_id", Template, "Template")):
        if name in values and (await db.execute(select(model.id).where(model.id == values[name]))).scalar_one_or_none() is None:
            raise field_error(name, f"{label} not found in this workspace", "INVALID_REFERENCE")


async def _new_campaign(db, user, values):
    await _references(db, values)
    _not_past(values["launch_at"])
    values.update(branch_id=user.branch_id, doc_no=await next_number(db, "CMP", user.branch), doc_date=local_today(), status="DRAFT")


async def _edit_campaign(db, user, row, changes):
    if row.status not in ("DRAFT", "SCHEDULED"):
        raise conflict("INVALID_STATE", "Sending has started. This campaign can no longer be edited.")
    if row.status == "SCHEDULED" and set(changes) - {"launch_at", "notes"}:
        raise conflict("INVALID_STATE", "The recipients and the message are fixed. Only the launch time can change.")
    await _references(db, changes)
    if "launch_at" in changes:
        _not_past(changes["launch_at"])


async def _campaign_names(db, user, rows):
    labels = await names(db, Segment.id, Segment.label, {r.segment_id for r in rows})
    subjects = await names(db, Template.id, Template.subject, {r.template_id for r in rows})
    counts = await service.counts(db, [r.id for r in rows])
    return [{"segment_label": labels.get(r.segment_id), "template_subject": r.subject or subjects.get(r.template_id), "counts": counts[r.id]} for r in rows]


async def _campaign_detail(db, user, row, data):
    stmt = select(Response.outcome, func.count(func.distinct(Response.recipient_id))).join(Recipient, Recipient.id == Response.recipient_id).where(Recipient.campaign_id == row.id).group_by(Response.outcome)
    data.update(responses={k: n for k, n in (await db.execute(stmt)).all()}, message_service=messaging.mode())


campaigns = Resource(
    path="campaigns", model=Campaign, module="mkt", label="Campaign", api="API-MKT-001–008",
    fields=("doc_no", "doc_date", "status", "segment_id", "template_id", "launch_at", "budget", "currency_code", "branch_id", "completed_at", "notes"),
    search=(Campaign.doc_no, Campaign.notes, Campaign.subject), filters={"status": Campaign.status, "segment_id": Campaign.segment_id, "template_id": Campaign.template_id},
    sorts=("doc_no", "doc_date", "launch_at", "budget", "status"), default_sort="-launch_at", create=CampaignCreate, update=CampaignUpdate,
    scope=scope_campaigns, before_create=_new_campaign, before_update=_edit_campaign, enrich=_campaign_names, detail=_campaign_detail,
)
campaigns_router = APIRouter(prefix="/campaigns", tags=["Campaign"], route_class=IdempotentRoute)


async def _released(db: AsyncSession, campaign: Campaign) -> Template:
    """FR-092."""
    template = (await db.execute(select(Template).where(Template.id == campaign.template_id))).scalar_one()
    if service.unresolved(template.subject, template.body):
        raise conflict("UNRESOLVED_VARIABLES", "The template has placeholders that cannot be filled in. Correct them first.")
    return template


class ScheduleRequest(Versioned):
    pass


@campaigns_router.post("/{id}/schedule")
async def schedule(id: uuid.UUID, payload: ScheduleRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-MKT-006, BR-MKT-02: fix the message and one recipient per address."""
    row = await campaigns.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.status != "DRAFT":
        raise conflict("INVALID_STATE", "Only a draft can be scheduled")
    _not_past(row.launch_at)
    template = await _released(db, row)
    segment = (await db.execute(select(Segment).where(Segment.id == row.segment_id))).scalar_one()
    counts, chosen = await service.audience(db, segment.filter_json)
    if not chosen:
        raise conflict("NO_RECIPIENTS", "Nobody in this segment may receive promotions")
    db.add_all(Recipient(campaign_id=row.id, channel_id=c, address_hash=h) for c, h in chosen)
    row.locale, row.subject, row.body = template.locale, template.subject, template.body
    row.status, row.submitted_at, row.submitted_by = "SCHEDULED", utc_now(), user.id
    await _flush(db)
    await audit.record(db, user, "schedule", "campaigns", row.id, {"status": "DRAFT"}, {"status": "SCHEDULED", **counts})
    await commit(db)
    return ok({**(await campaigns.read_one(db, user, row)), "audience": counts})


class LaunchRequest(Versioned):
    pass


@campaigns_router.post("/{id}/launch")
async def launch(id: uuid.UUID, payload: LaunchRequest, user: CurrentUser = Depends(can_manage), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-MKT-005: start now what the schedule would start by itself. Permission is checked again for each message."""
    row = await campaigns.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.status != "SCHEDULED":
        raise conflict("INVALID_STATE", "Only a scheduled campaign can be launched")
    if not service.is_due(row):  # FR-088
        raise conflict("TOO_EARLY", "The scheduled time has not come yet")
    if messaging.transport() is None:
        raise conflict("NO_MESSAGE_SERVICE", "No message service is connected yet. Ask your administrator.")
    await service.start(db, row, user)
    await commit(db)
    return ok(await campaigns.read_one(db, user, row))


class FinishRequest(Versioned):
    pass


@campaigns_router.post("/{id}/finish")
async def finish(id: uuid.UUID, payload: FinishRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-MKT-007: stop a running campaign. It also finishes by itself after the last message."""
    row = await campaigns.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.status != "RUNNING":
        raise conflict("INVALID_STATE", "Only a running campaign can be finished")
    await service.complete(db, row, user)
    await commit(db)
    return ok(await campaigns.read_one(db, user, row))


# ------------------------------------------------------------------ recipients (API-MKT-019 to 021) and responses (022, 023)
async def _people(db, channel_ids):
    stmt = select(Channel, Contact.full_name).join(Contact, Contact.id == Channel.contact_id).where(Channel.id.in_(channel_ids))
    return {c.id: {"contact_name": name, "medium": c.medium, "address": None if c.redacted_at else mask_address(c.address)} for c, name in (await db.execute(stmt)).all()}


async def _recipient_names(db, user, rows):
    numbers = await names(db, Campaign.id, Campaign.doc_no, {r.campaign_id for r in rows})
    people = await _people(db, {r.channel_id for r in rows})
    return [{"campaign_no": numbers.get(r.campaign_id), **people[r.channel_id]} for r in rows]


def _delivery(raw: str):
    if raw not in DELIVERY_STATES:
        raise field_error("filter", f"'{raw}' is not a valid value for delivery_state")
    return Recipient.delivery_state == raw


recipients = Resource(
    path="recipients", model=Recipient, module="mkt", label="Recipient", api="API-MKT-019–021",
    fields=("campaign_id", "channel_id", "delivery_state", "sent_at", "last_error"),
    search=(linked(Recipient.channel_id, select(Channel.id).join(Contact, Contact.id == Channel.contact_id), Contact.full_name),),
    filters={"campaign_id": Recipient.campaign_id, "delivery_state": _delivery, "channel_id": Recipient.channel_id}, sorts=("delivery_state", "sent_at"),
    scope=lambda stmt, user: stmt.where(Recipient.campaign_id.in_(visible_campaigns(user))), enrich=_recipient_names,
)


async def _response_names(db, user, rows):
    found = {r.id: r for r in (await db.execute(select(Recipient).where(Recipient.id.in_({x.recipient_id for x in rows})))).scalars()}
    numbers = await names(db, Campaign.id, Campaign.doc_no, {r.campaign_id for r in found.values()})
    people = await _people(db, {r.channel_id for r in found.values()})
    return [{"campaign_no": numbers.get(found[x.recipient_id].campaign_id), "contact_name": people[found[x.recipient_id].channel_id]["contact_name"]} for x in rows]


responses = Resource(
    path="responses", model=Response, module="mkt", label="Response", api="API-MKT-022–023", versioned=False, fields=("recipient_id", "event_key", "outcome"),
    search=(Response.event_key,), filters={"recipient_id": Response.recipient_id, "outcome": Response.outcome}, sorts=("outcome",),
    scope=lambda stmt, user: stmt.where(Response.recipient_id.in_(select(Recipient.id).where(Recipient.campaign_id.in_(visible_campaigns(user))))),
    enrich=_response_names,
)


# ------------------------------------------------------------------ the link in every promotion (Appendix K)
stop_router = APIRouter(prefix="/unsubscribe", tags=["Public"])


class StopRequest(Body):
    token: Annotated[str, Field(max_length=128)]


@stop_router.post("")
async def stop_promotions(payload: StopRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Public. The token is the only key: it names one address, cannot be guessed, and can do nothing but stop promotions."""
    await ratelimit.check(f"unsubscribe:{request.client.host if request.client else ''}", 30)
    ids = service.read_stop_token(payload.token)
    if ids is None:
        raise field_error("token", "This link is not valid", "INVALID_LINK")
    tenant_id, channel_id = ids
    await set_tenant(db, tenant_id)
    channel = (await db.execute(select(Channel).where(Channel.id == channel_id).with_for_update())).scalar_one_or_none()
    if channel is None:
        raise field_error("token", "This link is not valid", "INVALID_LINK")
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one()
    done = {"sender": tenant.display_name, "address": None if channel.redacted_at else mask_address(channel.address)}
    stmt = select(Preference).where(Preference.channel_id == channel_id, Preference.purpose == service.PURPOSE).with_for_update()
    row = (await db.execute(stmt)).scalar_one_or_none()
    now = utc_now()
    if row is None:
        row = Preference(channel_id=channel_id, purpose=service.PURPOSE, decision="GRANTED", effective=now)
        db.add(row)
        await db.flush()
    if row.decision == "WITHDRAWN":  # pressing twice changes nothing
        return ok(done)
    before = dump(row, "decision", "effective")
    last = select(Campaign.branch_id).join(Recipient, Recipient.campaign_id == Campaign.id).where(Recipient.channel_id == channel_id).order_by(Recipient.created_at.desc()).limit(1)
    branch_id = (await db.execute(last)).scalar_one_or_none()
    db.add(Withdrawal(preference_id=row.id, received=now, origin="Link in a message", branch_id=branch_id))
    row.decision, row.effective = "WITHDRAWN", now
    await _flush(db)
    await audit.record(db, audit.system(db, branch_id), "withdraw", "preferences", row.id, before, dump(row, *before), "Link in a message")
    await commit(db)
    return ok(done)


routers = [
    build_router(campaigns, campaigns_router), build_router(segments, segments_router), build_router(templates), build_router(recipients), build_router(responses), stop_router,
]
