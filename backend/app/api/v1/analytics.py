"""M13 Analytics: reports, subscriptions, snapshots, sales targets and campaign credit."""
import csv
import io
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1._sales import assignees, choices, require_assignee
from app.api.v1.campaigns import visible_campaigns
from app.api.v1.leads import Currency, _flush
from app.api.v1.pipeline import visible_deals
from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import field_error, unprocessable
from app.models.access import Branch, Membership, User
from app.models.analytics import Attribution, Report, SalesTarget, Snapshot, Subscription
from app.models.base import utc_now
from app.models.campaigns import Campaign
from app.models.sales import Opportunity
from app.services import audit, reports as service
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, like, ok, plain
from app.services.files import safe_cell
from app.services.idempotency import IdempotentRoute
from app.services.lookup import eligible_sellers, names, user_names

can_view, can_act, can_export = (require_permission("rpt", a) for a in ("view", "update", "export"))
OVERSEERS = (rbac.MANAGER, rbac.ANALYST)
Metric = Literal[tuple(service.METRICS)]  # type: ignore[valid-type]


# ------------------------------------------------------------------ reports (API-RPT-001 to 007)
class ReportFilters(Body):
    period: Literal[service.PERIODS]  # type: ignore[valid-type]
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    owner_id: Optional[uuid.UUID] = None

    @model_validator(mode="after")
    def _dates(self):
        if (self.period == "CUSTOM") != (self.date_from is not None and self.date_to is not None) or (self.period != "CUSTOM" and (self.date_from or self.date_to)):
            raise ValueError("Give both dates for CUSTOM, and none for the other periods")
        if self.date_from and self.date_from > self.date_to:
            raise ValueError("The first date is after the last date")
        return self


class ReportCreate(Body):
    title: Text255
    metric: Metric  # type: ignore[valid-type]
    filters: ReportFilters


class ReportUpdate(Versioned):
    title: Optional[Text255] = None
    metric: Optional[Metric] = None  # type: ignore[valid-type]
    filters: Optional[ReportFilters] = None


async def _check_report(db, metric, filters):
    owner = filters.get("owner_id")
    if not owner:
        return
    if not service.METRICS[metric].owner:
        raise field_error("filters", "This measure cannot be limited to one seller")
    if (await db.execute(select(User.id).where(User.id == uuid.UUID(str(owner))))).scalar_one_or_none() is None:
        raise field_error("filters", "Seller not found in this workspace", "INVALID_REFERENCE")


def _stored(filters):
    return {k: plain(v) for k, v in filters.items() if v is not None}


async def _new_report(db, user, values):
    values["filters"] = _stored(values["filters"])
    await _check_report(db, values["metric"], values["filters"])


async def _edit_report(db, user, row, changes):
    if "filters" in changes:
        changes["filters"] = _stored(changes["filters"])
    await _check_report(db, changes.get("metric", row.metric), changes.get("filters", row.filters))


async def _report_names(db, user, rows):
    owners = await user_names(db, {uuid.UUID(r.filters["owner_id"]) for r in rows if r.filters.get("owner_id")})
    return [
        {"kind": service.METRICS[r.metric].kind, "dated_by": service.METRICS[r.metric].dated_by, "owner_name": owners.get(uuid.UUID(r.filters["owner_id"])) if r.filters.get("owner_id") else None}
        for r in rows
    ]


reports = Resource(
    path="reports", model=Report, module="rpt", label="Report", api="API-RPT-001–007", fields=("title", "metric", "filters"), search=(Report.title,),
    filters={"metric": Report.metric}, sorts=("title", "metric"), default_sort="title", create=ReportCreate, update=ReportUpdate,
    scope=lambda stmt, user: stmt.where(Report.metric.in_(service.metrics_for(user.role))), before_create=_new_report, before_update=_edit_report,
    enrich=_report_names, duplicate=("DUPLICATE_REPORT", "A report with this title already exists"),
)
reports_router = APIRouter(prefix="/reports", tags=["Report"], route_class=IdempotentRoute)


@reports_router.get("/sellers")
async def report_sellers(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the seller filter."""
    return await choices(db, eligible_sellers(user.branch_id), q)


class RunRequest(Versioned):
    pass


@reports_router.post("/{id}/run")
async def run(id: uuid.UUID, payload: RunRequest, user: CurrentUser = Depends(can_view), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-RPT-005, BR-RPT-01. It changes nothing, so everyone who may read the report may run it, each within their own limits."""
    await ratelimit.check(f"report:{user.id}", 120)
    report = await reports.fetch(db, user, id)
    return ok({**(await reports.read_one(db, user, report)), "result": await service.run(db, user, report)})


@reports_router.get("/{id}/rows")
async def rows(
    id: uuid.UUID, group: Optional[str] = None, currency: Optional[str] = None, page: Annotated[int, Query(ge=1)] = 1,  # noqa: A002
    page_size: Annotated[int, Query(ge=1, le=100)] = 50, user: CurrentUser = Depends(can_view), db: AsyncSession = Depends(get_db),
):
    """FR-148: the records behind a figure."""
    report = await reports.fetch(db, user, id)
    data, total = await service.rows(db, user, report, group, currency, page, page_size)
    return ok(data, page=page, page_size=page_size, total=total)


class SnapshotRequest(Versioned):
    pass


@reports_router.post("/{id}/snapshot")
async def snapshot(id: uuid.UUID, payload: SnapshotRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-RPT-006, BR-RPT-02: keep the figures with the filters, rate and cutoff that produced them."""
    report = await reports.fetch(db, user, id)
    as_of = utc_now()
    result = await service.run(db, user, report, as_of)
    row = Snapshot(report_id=report.id, as_of=as_of, totals=result, branch_id=user.branch_id, created_by=user.id)
    db.add(row)
    await _flush(db)
    await audit.record(db, user, "snapshot", "reports", report.id, after={"snapshot_id": str(row.id), "as_of": as_of.isoformat()})
    await commit(db)
    return ok({**(await reports.read_one(db, user, report)), "snapshot_id": str(row.id), "result": result})


# ------------------------------------------------------------------ snapshots (API-RPT-013, 014)
def scope_snapshots(stmt, user):
    """The branch it was made for. Sellers and agents see only figures of their own work, so another person's snapshot is not theirs to read."""
    stmt = stmt.where(Snapshot.branch_id == user.branch_id, Snapshot.report_id.in_(select(Report.id).where(Report.metric.in_(service.metrics_for(user.role)))))
    return stmt.where(Snapshot.created_by == user.id) if user.role in (rbac.SELLER, rbac.AGENT) else stmt


async def _snapshot_names(db, user, rows):
    people = await user_names(db, {r.created_by for r in rows})
    return [{"report_title": r.totals["title"], "metric": r.totals["metric"], "created_by_name": people.get(r.created_by)} for r in rows]


snapshots = Resource(
    path="snapshots", model=Snapshot, module="rpt", label="Snapshot", api="API-RPT-013–014", versioned=False, fields=("report_id", "as_of", "totals"),
    filters={"report_id": Snapshot.report_id}, sorts=("as_of",), default_sort="-as_of", scope=scope_snapshots, enrich=_snapshot_names,
)
snapshots_router = APIRouter(prefix="/snapshots", tags=["Snapshot"], route_class=IdempotentRoute)


@snapshots_router.get("/{id}/export")
async def export_snapshot(id: uuid.UUID, user: CurrentUser = Depends(can_export), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """The frozen figures as a spreadsheet file: the same snapshot always gives the same file."""
    await ratelimit.check(f"export:{user.id}", get_settings().EXPORT_RATE_PER_MINUTE)
    row = await snapshots.fetch(db, user, id)
    t, buf = row.totals, io.StringIO(newline="")
    out = csv.writer(buf)
    for line in (
        ("Report", t["title"]), ("Measure", service.METRICS[t["metric"]].label), ("Branch", t["branch"]), ("From", t["date_from"] or ""), ("To", t["date_to"] or ""),
        ("Calculated at", t["as_of"]), ("KHR per USD", t["khr_per_usd"] or ""), (), ("Group", "Currency", "Value", "Numerator", "Denominator", "Records"),
    ):
        out.writerow([safe_cell(c) for c in line])
    for name, x in [*((g["group"], g) for g in t["groups"]), *(("Total", x) for x in t["totals"])]:
        out.writerow([safe_cell(c if c is not None else "") for c in (name, x["currency"], x["value"], x["numerator"], x["denominator"], x["records"])])
    await audit.record(db, user, "export", "snapshots", row.id, after={"rows": len(t["groups"])})
    await commit(db)
    headers = {"Content-Disposition": f'attachment; filename="snapshot-{row.as_of:%Y%m%d-%H%M}.csv"', "Cache-Control": "no-store"}
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv", headers=headers)


# ------------------------------------------------------------------ subscriptions (API-RPT-008 to 012)
Cadence = Literal["DAILY", "WEEKLY", "MONTHLY"]


class SubscriptionCreate(Body):
    report_id: uuid.UUID
    user_id: uuid.UUID
    cadence: Cadence


class SubscriptionUpdate(Versioned):
    cadence: Optional[Cadence] = None
    active: Optional[bool] = None


def _members(user: CurrentUser):
    active = select(Membership.user_id).join(Branch, Branch.id == Membership.branch_id).where(Membership.active, Branch.active, Branch.id == user.branch_id)
    return select(User).where(User.active, User.id.in_(active))


async def _new_subscription(db, user, values):
    report = (await db.execute(reports.scope(select(Report).where(Report.id == values["report_id"]), user))).scalar_one_or_none()
    if report is None:
        raise field_error("report_id", "Report not found in your scope", "INVALID_REFERENCE")
    values["branch_id"] = user.branch_id
    if await service.recipient(db, Subscription(user_id=values["user_id"], branch_id=user.branch_id), report) is None:
        raise field_error("user_id", "Choose an active member of this branch who may read this report", "INELIGIBLE_USER")


async def _subscription_names(db, user, rows):
    titles, people = await names(db, Report.id, Report.title, {r.report_id for r in rows}), await user_names(db, {r.user_id for r in rows})
    return [{"report_title": titles.get(r.report_id), "user_name": people.get(r.user_id)} for r in rows]


def scope_subscriptions(stmt, user):
    stmt = stmt.where(Subscription.branch_id == user.branch_id)
    return stmt if user.role in OVERSEERS else stmt.where(Subscription.user_id == user.id)


subscriptions = Resource(
    path="subscriptions", model=Subscription, module="rpt", label="Subscription", api="API-RPT-008–012", fields=("report_id", "user_id", "cadence", "active", "last_sent_on"),
    filters={"report_id": Subscription.report_id, "user_id": Subscription.user_id, "cadence": Subscription.cadence, "active": Subscription.active}, sorts=("cadence",),
    create=SubscriptionCreate, update=SubscriptionUpdate, scope=scope_subscriptions, before_create=_new_subscription, enrich=_subscription_names,
    duplicate=("DUPLICATE_SUBSCRIPTION", "This person already receives this report"),
)
subscriptions_router = APIRouter(prefix="/subscriptions", tags=["Subscription"], route_class=IdempotentRoute)


@subscriptions_router.get("/users")
async def subscribers(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the recipient field."""
    return await choices(db, _members(user), q)


# ------------------------------------------------------------------ sales targets (API-RPT-015 to 019)
Quota = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=4)]


class TargetCreate(Body):
    owner_id: uuid.UUID
    period: date  # any day of the month
    quota: Quota
    currency: Currency


class TargetUpdate(Versioned):
    quota: Optional[Quota] = None


async def _new_target(db, user, values):
    await require_assignee(db, assignees(user), values["owner_id"])
    values.update(branch_id=user.branch_id, period=values["period"].replace(day=1))


def scope_targets(stmt, user):
    stmt = stmt.where(SalesTarget.branch_id == user.branch_id)
    return stmt.where(SalesTarget.owner_id == user.id) if user.role == rbac.SELLER else stmt


async def _target_names(db, user, rows):
    owners = await user_names(db, {r.owner_id for r in rows})
    return [{"owner_name": owners.get(r.owner_id)} for r in rows]


targets = Resource(
    path="targets-sales", model=SalesTarget, module="rpt", label="Sales target", api="API-RPT-015–019", fields=("owner_id", "period", "quota", "currency"),
    filters={"owner_id": SalesTarget.owner_id, "currency": SalesTarget.currency}, sorts=("period", "quota"), default_sort="-period", create=TargetCreate, update=TargetUpdate,
    scope=scope_targets, before_create=_new_target, enrich=_target_names, duplicate=("DUPLICATE_TARGET", "This seller already has a target in this currency for this month"),
)


# ------------------------------------------------------------------ attributions (API-RPT-020 to 024)
Weight = Annotated[int, Field(ge=1, le=100)]


class AttributionCreate(Body):
    opportunity_id: uuid.UUID
    campaign_id: uuid.UUID
    weight: Weight


class AttributionUpdate(Versioned):
    weight: Optional[Weight] = None


async def _cap(db: AsyncSession, opportunity_id: uuid.UUID, weight: int, besides: Optional[uuid.UUID] = None) -> None:
    """FR-156. The deal stays locked until commit, so two people cannot pass the limit together."""
    await db.execute(select(Opportunity.id).where(Opportunity.id == opportunity_id).with_for_update())
    stmt = select(func.coalesce(func.sum(Attribution.weight), 0)).where(Attribution.opportunity_id == opportunity_id)
    used = (await db.execute(stmt.where(Attribution.id != besides) if besides else stmt)).scalar_one()
    if used + weight > 100:
        raise unprocessable("CREDIT_EXCEEDED", f"All campaigns together may get at most 100 percent. {100 - used} percent is left.")


def _started(user: CurrentUser):
    return visible_campaigns(user).where(Campaign.status.in_(("RUNNING", "COMPLETED")))


async def _new_credit(db, user, values):
    if (await db.execute(visible_deals(user).where(Opportunity.id == values["opportunity_id"]))).scalar_one_or_none() is None:
        raise field_error("opportunity_id", "Deal not found in your scope", "INVALID_REFERENCE")
    if (await db.execute(_started(user).where(Campaign.id == values["campaign_id"]))).scalar_one_or_none() is None:
        raise field_error("campaign_id", "Choose a campaign of your branch that has started", "INVALID_REFERENCE")
    await _cap(db, values["opportunity_id"], values["weight"])


async def _edit_credit(db, user, row, changes):
    if "weight" in changes:
        await _cap(db, row.opportunity_id, changes["weight"], row.id)


async def _credit_names(db, user, rows):
    deals = await names(db, Opportunity.id, Opportunity.doc_no, {r.opportunity_id for r in rows})
    campaigns = await names(db, Campaign.id, Campaign.doc_no, {r.campaign_id for r in rows})
    return [{"opportunity_no": deals.get(r.opportunity_id), "campaign_no": campaigns.get(r.campaign_id)} for r in rows]


attributions = Resource(
    path="attributions", model=Attribution, module="rpt", label="Attribution", api="API-RPT-020–024", fields=("opportunity_id", "campaign_id", "weight"),
    filters={"opportunity_id": Attribution.opportunity_id, "campaign_id": Attribution.campaign_id}, sorts=("weight",), create=AttributionCreate, update=AttributionUpdate,
    scope=lambda stmt, user: stmt.where(Attribution.opportunity_id.in_(visible_deals(user))), before_create=_new_credit, before_update=_edit_credit,
    enrich=_credit_names, duplicate=("DUPLICATE_ATTRIBUTION", "This campaign already has credit for this deal"),
)
attributions_router = APIRouter(prefix="/attributions", tags=["Attribution"], route_class=IdempotentRoute)


async def _doc_choices(db: AsyncSession, ids, model, q: str):
    """Numbers only: analysts have no access to the records themselves (section 16.3)."""
    stmt = select(model.id, model.doc_no, model.status).where(model.id.in_(ids), model.doc_no.ilike(like(q.strip()), escape="\\"))
    return ok([{"id": str(i), "doc_no": no, "status": status} for i, no, status in (await db.execute(stmt.order_by(model.doc_no.desc()).limit(20))).all()])


@attributions_router.get("/deals")
async def credit_deals(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the deal field."""
    return await _doc_choices(db, visible_deals(user), Opportunity, q)


@attributions_router.get("/campaigns")
async def credit_campaigns(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the campaign field."""
    return await _doc_choices(db, _started(user), Campaign, q)


routers = [
    build_router(reports, reports_router), build_router(subscriptions, subscriptions_router), build_router(snapshots, snapshots_router),
    build_router(targets), build_router(attributions, attributions_router),
]
