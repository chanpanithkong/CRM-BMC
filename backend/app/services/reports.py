"""The 17 measures of SRS section 20. Each is one query of source rows; totals and drill-down both read from it.

A row has: grp, ref, happened, state, currency, num, den. Every query is limited to the reader's branch, and to their own
work for sellers and support agents, so a figure can never include a record its reader may not count.
"""
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import CompoundSelect, Select, Numeric, String, case, cast, func, literal, null, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.config import get_settings
from app.core.deps import CurrentUser
from app.core.exceptions import forbidden
from app.models.access import Branch, Membership, User
from app.models.analytics import Report, SalesTarget, Subscription
from app.models.base import utc_now
from app.models.campaigns import ATTEMPTED, Campaign, Recipient
from app.models.governance import AuditEvent
from app.models.integration import Import, ImportRow
from app.models.platform import Notification
from app.models.privacy import Preference, Withdrawal
from app.models.quotes import Quote
from app.models.renewals import Agreement, Survey
from app.models.sales import Lead, Loss, Opportunity, Source, Stage, Task
from app.models.support import Case, Escalation, Queue
from app.services.crud import plain
from app.services.numbering import local_today
from app.services.quotes import is_current
from app.services.rates import current_rate

PERIODS = ("ALL", "THIS_MONTH", "LAST_MONTH", "THIS_QUARTER", "THIS_YEAR", "LAST_30_DAYS", "CUSTOM")


def period(filters: dict[str, Any], today: date) -> tuple[Optional[date], Optional[date]]:
    """First and last day, in the local reporting calendar."""
    name, first = filters["period"], today.replace(day=1)
    if name == "CUSTOM":
        return date.fromisoformat(filters["date_from"]), date.fromisoformat(filters["date_to"])
    if name == "THIS_MONTH":
        return first, today
    if name == "LAST_MONTH":
        return (first - timedelta(days=1)).replace(day=1), first - timedelta(days=1)
    if name == "THIS_QUARTER":
        return date(today.year, (today.month - 1) // 3 * 3 + 1, 1), today
    if name == "THIS_YEAR":
        return date(today.year, 1, 1), today
    return (today - timedelta(days=29), today) if name == "LAST_30_DAYS" else (None, None)


@dataclass
class Ask:
    user: CurrentUser
    start: Optional[date]
    end: Optional[date]
    as_of: datetime
    owner_id: Optional[uuid.UUID] = None

    def on(self, column: Any) -> list[Any]:
        """A calendar date inside the period."""
        return [*([column >= self.start] if self.start else []), *([column <= self.end] if self.end else [])]

    def at(self, column: Any) -> list[Any]:
        """A moment inside the period: local midnight to local midnight."""
        zone = ZoneInfo(get_settings().TZ)
        out = [column >= datetime.combine(self.start, time(), zone)] if self.start else []
        return out + ([column < datetime.combine(self.end + timedelta(days=1), time(), zone)] if self.end else [])

    def mine(self, model: Any) -> list[Any]:
        """Branch records; a seller's own only; and the chosen owner's when the report names one."""
        own = self.user.id if self.user.role == rbac.SELLER else None
        return [model.branch_id == self.user.branch_id, *(model.owner_id == x for x in (own, self.owner_id) if x)]


def _row(grp: Any, ref: Any, happened: Any, *, state: Any = None, currency: Any = None, num: Any = 1, den: Any = 1) -> Select[Any]:
    def text(x: Any) -> Any:
        return cast(x if x is not None else null(), String)

    out: Select[Any] = select(
        text(grp).label("grp"), text(ref).label("ref"), happened.label("happened"),
        text(state).label("state"), text(currency).label("currency"),
        cast(num, Numeric(24, 6)).label("num"), cast(den, Numeric(24, 6)).label("den"),  # type: ignore[assignment]
    )
    return out


def _flag(condition: Any) -> Any:
    return case((condition, 1), else_=0)


def _lead_conversion(a: Ask) -> Select[Any]:
    return _row(Source.label, Lead.doc_no, Lead.doc_date, state=Lead.status, num=_flag(Lead.status == "CONVERTED")).join(Source, Source.id == Lead.source_id).where(*a.mine(Lead), *a.on(Lead.doc_date))


def _routing_backlog(a: Ask) -> Select[Any]:
    return _row(User.full_name, Lead.doc_no, Lead.doc_date, state=Lead.status).join(User, User.id == Lead.owner_id).where(Lead.status == "NEW", *a.mine(Lead), *a.on(Lead.doc_date))


def _deals(a: Ask, grp: Any, happened: Any, **kw: Any) -> Select[Any]:
    return _row(grp, Opportunity.doc_no, happened, state=Opportunity.status, **kw).where(*a.mine(Opportunity))


def _open_pipeline(a: Ask) -> Select[Any]:
    stmt = _deals(a, Stage.label, Opportunity.close_date, currency=Opportunity.currency_code, num=Opportunity.amount)
    return stmt.join(Stage, Stage.id == Opportunity.stage_id).where(Opportunity.status == "OPEN", *a.on(Opportunity.close_date))


def _weighted_pipeline(a: Ask) -> Select[Any]:
    stmt = _deals(a, User.full_name, Opportunity.close_date, currency=Opportunity.currency_code, num=Opportunity.amount * Opportunity.probability / 100)
    return stmt.join(User, User.id == Opportunity.owner_id).where(Opportunity.status == "OPEN", *a.on(Opportunity.close_date))


def _win_rate(a: Ask) -> Select[Any]:
    stmt = _deals(a, User.full_name, Opportunity.completed_at, num=_flag(Opportunity.status == "WON"))
    return stmt.join(User, User.id == Opportunity.owner_id).where(Opportunity.status.in_(("WON", "LOST")), *a.at(Opportunity.completed_at))


def _lost(a: Ask) -> Select[Any]:
    return _deals(a, Loss.reason, Opportunity.completed_at).join(Loss, Loss.opportunity_id == Opportunity.id).where(Opportunity.status == "LOST", *a.at(Opportunity.completed_at))


def _overdue_work(a: Ask) -> Select[Any]:
    return _row(User.full_name, Task.doc_no, Task.due, state=Task.status).join(User, User.id == Task.owner_id).where(Task.status == "OPEN", Task.due < a.as_of, *a.mine(Task), *a.at(Task.due))


def _quote_exposure(a: Ask) -> Select[Any]:
    stmt = _row(Quote.currency_code, Quote.doc_no, Quote.doc_date, state=Quote.status, currency=Quote.currency_code, num=Quote.total)
    return stmt.join(Opportunity, Opportunity.id == Quote.opportunity_id).where(
        Quote.status == "ISSUED", Quote.expires >= local_today(), is_current(), *a.mine(Opportunity), *a.on(Quote.doc_date))


def _suppression(a: Ask) -> Select[Any]:
    taken_back = select(Withdrawal.preference_id, func.max(Withdrawal.received).label("received")).where(
        Withdrawal.branch_id == a.user.branch_id, *a.at(Withdrawal.received)).group_by(Withdrawal.preference_id).subquery()
    return _row(Preference.purpose, None, taken_back.c.received, state=Preference.decision).join(taken_back, taken_back.c.preference_id == Preference.id)


def _campaign_delivery(a: Ask) -> Select[Any]:
    stmt = _row(Campaign.doc_no, Campaign.doc_no, Recipient.sent_at, state=Recipient.delivery_state, num=_flag(Recipient.delivery_state == "DELIVERED"))
    return stmt.join(Campaign, Campaign.id == Recipient.campaign_id).where(
        Campaign.branch_id == a.user.branch_id, Recipient.delivery_state.in_(ATTEMPTED), *a.at(Recipient.sent_at))


def _cases(a: Ask, grp: Any, **kw: Any) -> Select[Any]:
    own = [Case.assignee_id == a.user.id] if a.user.role == rbac.AGENT else []
    return _row(grp, Case.doc_no, Case.created_at, state=Case.status, **kw).where(Case.branch_id == a.user.branch_id, *own)


def _case_response(a: Ask) -> Select[Any]:
    return _cases(a, Case.priority, num=Case.response_minutes).where(Case.response_minutes.is_not(None), *a.at(Case.created_at))


def _escalation_load(a: Ask) -> Select[Any]:
    raised = select(Escalation.id).where(Escalation.case_id == Case.id, *a.at(Escalation.due_at)).correlate(Case).exists()
    return _cases(a, Queue.label).join(Queue, Queue.id == Case.queue_id).where(raised)


def _agreements(a: Ask, stmt: Select[Any]) -> Select[Any]:
    return stmt.join(Opportunity, Opportunity.id == Agreement.opportunity_id).where(*a.mine(Opportunity))


def _renewal_exposure(a: Ask) -> Select[Any]:
    today = a.as_of.astimezone(ZoneInfo(get_settings().TZ)).date()
    monday = today - timedelta(days=today.weekday())
    weeks = [monday + timedelta(weeks=n) for n in range(6)]
    week = case(*((Agreement.ends < w + timedelta(weeks=1), w.isoformat()) for w in weeks[:-1]), else_=weeks[-1].isoformat())
    stmt = _row(week, Agreement.doc_no, Agreement.ends, state=Agreement.status, currency=Agreement.currency_code, num=Agreement.annual_amount)
    return _agreements(a, stmt).where(Agreement.status == "ACTIVE", Agreement.ends >= today, Agreement.ends <= today + timedelta(days=30))


def _survey_score(a: Ask) -> Select[Any]:
    stmt = _row(Agreement.doc_no, Agreement.doc_no, Survey.created_at, num=Survey.rating).select_from(Survey).join(Agreement, Agreement.id == Survey.agreement_id)
    return _agreements(a, stmt).where(*a.at(Survey.created_at))


def _import_errors(a: Ask) -> Select[Any]:
    stmt = _row(Import.doc_no, Import.doc_no + " / " + cast(ImportRow.row_no, String), ImportRow.created_at, state=ImportRow.error_code)
    return stmt.join(Import, Import.id == ImportRow.import_id).where(Import.branch_id == a.user.branch_id, ImportRow.error_code.not_in(("", "OK")), *a.at(ImportRow.created_at))


def _privileged_changes(a: Ask) -> Select[Any]:
    who = func.coalesce(User.full_name, "System")
    stmt = _row(AuditEvent.action + " · " + who, cast(AuditEvent.seq, String), AuditEvent.created_at, state=AuditEvent.action)
    return stmt.select_from(AuditEvent).outerjoin(User, User.id == AuditEvent.actor_id).where(AuditEvent.branch_id == a.user.branch_id, *a.at(AuditEvent.created_at))


def _quota_attainment(a: Ask) -> CompoundSelect[Any]:
    won = _row(User.full_name, Opportunity.doc_no, cast(Opportunity.completed_at, String), state=Opportunity.status, currency=Opportunity.currency_code, num=Opportunity.amount, den=0)
    won = won.join(User, User.id == Opportunity.owner_id).where(Opportunity.status == "WON", *a.mine(Opportunity), *a.at(Opportunity.completed_at))
    months = [SalesTarget.period >= a.start.replace(day=1)] if a.start else []
    quota = _row(User.full_name, None, cast(SalesTarget.period, String), state=literal("QUOTA"), currency=SalesTarget.currency, num=0, den=SalesTarget.quota)
    quota = quota.join(User, User.id == SalesTarget.owner_id).where(*a.mine(SalesTarget), *months, *([SalesTarget.period <= a.end] if a.end else []))
    return union_all(won, quota)


@dataclass(frozen=True)
class Metric:
    label: str
    kind: str  # PERCENT, COUNT, AMOUNT or AVERAGE
    build: Callable[[Ask], Any]
    dated_by: str  # what the period filter looks at
    owner: bool = True  # can be narrowed to one seller
    agent: bool = False  # covers a support agent's own work


METRICS: dict[str, Metric] = {
    "LEAD_CONVERSION": Metric("Lead conversion", "PERCENT", _lead_conversion, "Lead created"),
    "ROUTING_BACKLOG": Metric("Routing backlog", "COUNT", _routing_backlog, "Lead created"),
    "OPEN_PIPELINE": Metric("Open pipeline", "AMOUNT", _open_pipeline, "Expected close date"),
    "WEIGHTED_PIPELINE": Metric("Weighted pipeline", "AMOUNT", _weighted_pipeline, "Expected close date"),
    "WIN_RATE": Metric("Win rate", "PERCENT", _win_rate, "Decision date"),
    "LOST_OPPORTUNITIES": Metric("Lost opportunities", "COUNT", _lost, "Decision date"),
    "OVERDUE_WORK": Metric("Overdue work", "COUNT", _overdue_work, "Task due"),
    "QUOTE_EXPOSURE": Metric("Quote exposure", "AMOUNT", _quote_exposure, "Quote issued"),
    "SUPPRESSION": Metric("Suppression", "COUNT", _suppression, "Withdrawal received", owner=False),
    "CAMPAIGN_DELIVERY": Metric("Campaign delivery", "PERCENT", _campaign_delivery, "Message sent", owner=False),
    "CASE_RESPONSE": Metric("Case response", "AVERAGE", _case_response, "Case opened", owner=False, agent=True),
    "ESCALATION_LOAD": Metric("Escalation load", "COUNT", _escalation_load, "Escalation due", owner=False, agent=True),
    "RENEWAL_EXPOSURE": Metric("Renewal exposure", "AMOUNT", _renewal_exposure, "Always the next 30 days"),
    "SURVEY_SCORE": Metric("Survey score", "AVERAGE", _survey_score, "Survey recorded"),
    "IMPORT_ERRORS": Metric("Import errors", "COUNT", _import_errors, "Import checked", owner=False),
    "PRIVILEGED_CHANGES": Metric("Privileged changes", "COUNT", _privileged_changes, "Change made", owner=False),
    "QUOTA_ATTAINMENT": Metric("Quota attainment", "PERCENT", _quota_attainment, "Decision date"),
}


def metrics_for(role: str) -> list[str]:
    """Sellers and agents see measures of their own work only (section 16.3)."""
    if role == rbac.SELLER:
        return [k for k, m in METRICS.items() if m.owner]
    if role == rbac.AGENT:
        return [k for k, m in METRICS.items() if m.agent]
    names_people = role in (rbac.ADMIN, rbac.AUDITOR, rbac.MANAGER, rbac.ANALYST)
    return [k for k in METRICS if names_people or k != "PRIVILEGED_CHANGES"]


def ask(user: CurrentUser, report: Report, as_of: datetime) -> Ask:
    if report.metric not in metrics_for(user.role):
        raise forbidden("This report covers more than your own work")
    start, end = period(report.filters, as_of.astimezone(ZoneInfo(get_settings().TZ)).date())
    owner = report.filters.get("owner_id")
    return Ask(user, start, end, as_of, uuid.UUID(owner) if owner else None)


def _value(kind: str, num: Decimal, den: Decimal) -> Optional[Decimal]:
    if kind in ("COUNT", "AMOUNT"):
        return num
    if not den:
        return None  # shown as a dash
    return (num / den * (100 if kind == "PERCENT" else 1)).quantize(Decimal("0.01"), ROUND_HALF_UP)


def _figures(kind: str, num: Decimal, den: Decimal, records: int) -> dict[str, Any]:
    num, den = (Decimal(x or 0).quantize(Decimal("0.0001"), ROUND_HALF_UP) for x in (num, den))
    return {"records": records, "value": plain(_value(kind, num, den)), "numerator": plain(num), "denominator": plain(den)}


async def run(db: AsyncSession, user: CurrentUser, report: Report, as_of: Optional[datetime] = None) -> dict[str, Any]:
    """Grouped figures and a total per currency. Currencies are never added together."""
    as_of = as_of or utc_now()
    metric, question = METRICS.get(report.metric), ask(user, report, as_of)
    src = metric.build(question).subquery()  # type: ignore[union-attr]
    stmt = select(src.c.grp, src.c.currency, func.sum(src.c.num), func.sum(src.c.den), func.count()).group_by(src.c.grp, src.c.currency).order_by(src.c.currency, src.c.grp)
    rows = (await db.execute(stmt)).all()
    totals: dict[Optional[str], list[Any]] = {}
    for _, currency, num, den, n in rows:
        t = totals.setdefault(currency, [Decimal(0), Decimal(0), 0])
        t[0], t[1], t[2] = t[0] + Decimal(num or 0), t[1] + Decimal(den or 0), t[2] + n
    rate = await current_rate(db)
    return {
        "title": report.title, "metric": report.metric, "kind": metric.kind, "dated_by": metric.dated_by, "filters": report.filters,  # type: ignore[union-attr]
        "date_from": plain(question.start), "date_to": plain(question.end), "as_of": plain(as_of), "branch": user.branch.branch_code,
        "own_work_only": user.role in (rbac.SELLER, rbac.AGENT), "khr_per_usd": plain(rate.khr_per_usd) if rate else None,
        "groups": [{"group": grp, "currency": currency, **_figures(metric.kind, num, den, n)} for grp, currency, num, den, n in rows],  # type: ignore[union-attr]
        "totals": [{"currency": currency, **_figures(metric.kind, *t)} for currency, t in totals.items()],  # type: ignore[union-attr]
    }


async def rows(db: AsyncSession, user: CurrentUser, report: Report, group: Optional[str], currency: Optional[str], page: int, page_size: int) -> tuple[list[dict[str, Any]], int]:
    """FR-148, NFR-37: the records behind a figure, under the same limits. Numbers and dates only, no names of customers."""
    src = METRICS[report.metric].build(ask(user, report, utc_now())).subquery()
    stmt = select(src)
    if group is not None:
        stmt = stmt.where(src.c.grp == group)
    if currency is not None:
        stmt = stmt.where(src.c.currency == currency)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    found = (await db.execute(stmt.order_by(src.c.happened.desc(), src.c.ref).offset((page - 1) * page_size).limit(page_size))).mappings().all()
    return [{**{k: plain(r[k]) for k in ("ref", "happened", "state", "currency")}, "group": r["grp"], "amount": plain(r["num"]) if r["currency"] else None} for r in found], total


# ------------------------------------------------------------------ scheduled delivery
def is_due(sub: Subscription, today: date) -> bool:
    last = sub.last_sent_on
    if last is None:
        return True
    return last < {"DAILY": today, "WEEKLY": today - timedelta(days=6), "MONTHLY": today.replace(day=1)}[sub.cadence]


async def recipient(db: AsyncSession, sub: Subscription, report: Report) -> Optional[CurrentUser]:
    """FR-150: who the subscriber is today, not when they subscribed. None when they may no longer read this report."""
    stmt = select(User, Membership, Branch).join(Membership, Membership.user_id == User.id).join(Branch, Branch.id == Membership.branch_id).where(
        User.id == sub.user_id, Branch.id == sub.branch_id, User.active, Membership.active, Branch.active)
    found = (await db.execute(stmt)).one_or_none()
    if found is None:
        return None
    user = CurrentUser(found[0], None, found[1], found[2])  # type: ignore[arg-type]  # no session: nobody is signed in
    return user if user.can("rpt", "view") and report.metric in metrics_for(user.role) else None


def headline(result: dict[str, Any]) -> str:
    unit = "%" if result["kind"] == "PERCENT" else ""
    return " · ".join(f"{t['currency'] + ' ' if t['currency'] else ''}{t['value'] if t['value'] is not None else '—'}{unit if t['value'] is not None else ''}" for t in result["totals"]) or "—"


async def deliver(db: AsyncSession, today: Optional[date] = None) -> tuple[int, int]:
    """Send each due subscription once, calculated with the reader's own limits. The full figures open after sign-in."""
    today, sent, withheld = today or local_today(), 0, 0
    stmt = select(Subscription, Report).join(Report, Report.id == Subscription.report_id).where(Subscription.active).with_for_update(of=Subscription)
    for sub, report in (await db.execute(stmt)).all():
        if not is_due(sub, today):
            continue
        user = await recipient(db, sub, report)
        if user is None:
            withheld += 1
            continue
        result = await run(db, user, report)
        db.add(Notification(user_id=user.id, title="Report ready", message=f"{report.title}: {headline(result)}", href=f"/reports?open={report.id}", topic=f"report:{sub.id}"))
        sub.last_sent_on = today
        sent += 1
    await db.flush()
    return sent, withheld
