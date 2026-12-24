"""M13 acceptance: AC-145 to AC-156."""
import asyncio
import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, update

from app.core import rbac
from app.models.access import Branch, Membership
from app.models.analytics import Attribution, Report, SalesTarget, Snapshot, Subscription
from app.models.base import utc_now
from app.models.campaigns import Campaign
from app.models.platform import Notification
from app.models.sales import Opportunity, Stage
from app.services import reports as service
from app.services.numbering import local_today
from tests.conftest import IS_POSTGRES, PASSWORDS, code, count, new_member, sign_in
from tests.sales import new_deal

GONE = str(uuid.uuid4())
BULK = {"synchronize_session": False}
TODAY = local_today()


async def report(people, metric, by=None, **filters):
    return await (by or people.analyst).make("/reports", title=uuid.uuid4().hex, metric=metric, filters={"period": "ALL", **filters})


async def run(caller, r):
    return (await caller.make(f"/reports/{r['id']}/run", 200))["result"]


async def deals(db, owner, branch, *states, amount=100, currency="USD", probability=50, when=None):
    """Deals written directly: decisions are dated and may lie in the past."""
    sample = (await db.execute(select(Opportunity).limit(1))).scalar_one()
    stage = (await db.execute(select(Stage).limit(1))).scalar_one()
    for status in states:
        db.add(Opportunity(
            branch_id=branch, doc_no=uuid.uuid4().hex, doc_date=TODAY, status=status, account_id=sample.account_id, contact_id=sample.contact_id, owner_id=owner, stage_id=stage.id,
            amount=Decimal(amount), currency_code=currency, probability=probability, close_date=TODAY, completed_at=(when or utc_now()) if status != "OPEN" else None,
        ))
    await db.commit()


@pytest.fixture
async def rep(people, db):
    """A new seller, so that figures can be checked exactly."""
    user, _ = await new_member(people, f"{uuid.uuid4().hex[:8]}@tonle.test")
    branch = (await db.execute(select(Branch.id).where(Branch.branch_code == "PP"))).scalar_one()
    return uuid.UUID(user["id"]), branch


async def test_ac_145_win_rate_counts_decisions_only(people, db, rep):
    await deals(db, *rep, *["WON"] * 8, *["LOST"] * 2, *["OPEN"] * 5)
    out = await run(people.analyst, await report(people, "WIN_RATE", owner_id=str(rep[0])))
    assert out["totals"] == [{"currency": None, "records": 10, "value": "80", "numerator": "8", "denominator": "10"}]
    await deals(db, *rep, "LOST", when=utc_now() - timedelta(days=60))
    recent = await run(people.analyst, await report(people, "WIN_RATE", owner_id=str(rep[0]), period="LAST_30_DAYS"))
    assert recent["totals"][0]["value"] == "80"
    empty = await run(people.analyst, await report(people, "WIN_RATE", owner_id=str(rep[0]), period="CUSTOM", date_from="2020-01-01", date_to="2020-01-31"))
    assert empty["totals"] == [] and empty["groups"] == []


async def test_ac_146_and_152_a_snapshot_never_changes(people, db, rep):
    await deals(db, *rep, "OPEN", amount=900, probability=60)
    r = await report(people, "WEIGHTED_PIPELINE", owner_id=str(rep[0]))
    snap = await people.analyst.make(f"/reports/{r['id']}/snapshot", 200)
    assert snap["result"]["totals"][0]["value"] == "540"
    before = await people.analyst.data(f"/snapshots/{snap['snapshot_id']}")
    await db.execute(update(Opportunity).where(Opportunity.owner_id == rep[0]).values(amount=1000), execution_options=BULK)
    await db.commit()
    fresh = await people.analyst.data(f"/reports/{r['id']}")
    await people.analyst.patch(f"/reports/{r['id']}", {"title": "Renamed " + uuid.uuid4().hex, "row_version": fresh["row_version"]})
    assert (await run(people.analyst, r))["totals"][0]["value"] == "600"
    after = await people.analyst.data(f"/snapshots/{snap['snapshot_id']}")
    assert after == before and after["totals"]["totals"][0]["value"] == "540" and after["totals"]["khr_per_usd"] == "4100"
    files = [await people.manager.get(f"/snapshots/{snap['snapshot_id']}/export") for _ in range(2)]
    assert files[0].status_code == 200 and files[0].content == files[1].content and b"540" in files[0].content
    assert (await people.analyst.get(f"/snapshots/{snap['snapshot_id']}/export")).status_code == 403


async def test_ac_147_report_fields(people, db):
    body = {"title": "Bad", "metric": "WIN_RATE", "filters": {"period": "ALL"}}
    before = await count(db, Report)
    for name in body:
        assert (await people.analyst.post("/reports", {k: v for k, v in body.items() if k != name})).status_code == 422
    for filters in ({}, {"period": "EVER"}, {"period": "CUSTOM"}, {"period": "ALL", "date_from": "2026-01-01"}, {"period": "ALL", "sql": "x"},
                    {"period": "CUSTOM", "date_from": "2026-02-01", "date_to": "2026-01-01"}, {"period": "ALL", "owner_id": GONE}):
        assert (await people.analyst.post("/reports", {**body, "filters": filters})).status_code == 422
    assert (await people.analyst.post("/reports", {**body, "metric": "PROFIT"})).status_code == 422
    assert (await people.analyst.post("/reports", {**body, "metric": "SUPPRESSION", "filters": {"period": "ALL", "owner_id": people.seller.user_id}})).status_code == 422
    assert await count(db, Report) == before


async def test_ac_148_figures_and_records_stay_in_the_branch(people, db, rep):
    sr = (await db.execute(select(Branch.id).where(Branch.branch_code == "SR"))).scalar_one()
    await deals(db, rep[0], rep[1], "OPEN", amount=10)
    await deals(db, rep[0], sr, "OPEN", amount=999)
    r = await report(people, "OPEN_PIPELINE", owner_id=str(rep[0]))
    assert (await run(people.analyst, r))["totals"][0]["value"] == "10"
    detail = (await people.analyst.get(f"/reports/{r['id']}/rows")).json()
    assert detail["meta"]["total"] == 1 and detail["data"][0]["amount"] == "10"
    assert set(detail["data"][0]) == {"ref", "happened", "state", "currency", "group", "amount"}
    everyone = await report(people, "OPEN_PIPELINE")
    mine = await run(people.seller, everyone)
    assert mine["own_work_only"] and sum(t["records"] for t in mine["totals"]) == await count(
        db, Opportunity, Opportunity.owner_id == uuid.UUID(people.seller.user_id), Opportunity.branch_id == rep[1], Opportunity.status == "OPEN")


async def test_currencies_are_never_added_together(people, db, rep):
    await deals(db, *rep, "OPEN", amount=5)
    await deals(db, *rep, "OPEN", amount=4000, currency="KHR")
    totals = (await run(people.analyst, await report(people, "OPEN_PIPELINE", owner_id=str(rep[0]))))["totals"]
    assert {t["currency"]: t["value"] for t in totals} == {"USD": "5", "KHR": "4000"}


@pytest.mark.parametrize("metric", list(service.METRICS))
async def test_every_measure_runs_and_its_records_match(people, metric):
    for filters in ({"period": "ALL"}, {"period": "THIS_MONTH"}, {"period": "THIS_QUARTER"}, {"period": "LAST_MONTH"}):
        r = await report(people, metric, **filters)
        out = await run(people.manager, r)
        rows = (await people.manager.get(f"/reports/{r['id']}/rows?page_size=1")).json()
        assert rows["meta"]["total"] == sum(g["records"] for g in out["groups"]) == sum(t["records"] for t in out["totals"])
        for g in out["groups"][:1]:
            if g["group"]:
                one = await people.manager.get(f"/reports/{r['id']}/rows", params={"group": g["group"], **({"currency": g["currency"]} if g["currency"] else {})})
                assert one.json()["meta"]["total"] == g["records"]


async def test_readers_get_only_what_their_role_covers(people):
    privileged, cases = await report(people, "PRIVILEGED_CHANGES"), await report(people, "CASE_RESPONSE")
    for who, sees in (("seller", (404, 404)), ("agent", (404, 200)), ("marketer", (404, 200)), ("auditor", (200, 200))):
        assert ((await getattr(people, who).get(f"/reports/{privileged['id']}")).status_code, (await getattr(people, who).get(f"/reports/{cases['id']}")).status_code) == sees, who
    assert (await people.seller.post("/reports", {"title": "x", "metric": "WIN_RATE", "filters": {"period": "ALL"}})).status_code == 403


async def test_ac_149_subscription_fields(people, db):
    r = await report(people, "PRIVILEGED_CHANGES")
    body = {"report_id": r["id"], "user_id": people.manager.user_id, "cadence": "DAILY"}
    before = await count(db, Subscription)
    for name in body:
        assert (await people.analyst.post("/subscriptions", {k: v for k, v in body.items() if k != name})).status_code == 422
    for extra in ({"report_id": GONE}, {"user_id": GONE}, {"cadence": "HOURLY"}, {"user_id": people.seller.user_id}):
        assert (await people.analyst.post("/subscriptions", {**body, **extra})).status_code == 422
    assert await count(db, Subscription) == before
    await people.analyst.make("/subscriptions", **body)
    assert code(await people.analyst.post("/subscriptions", body)) == "DUPLICATE_SUBSCRIPTION"


async def test_ac_150_access_is_checked_again_at_delivery(people, db):
    user, member = await new_member(people, f"{uuid.uuid4().hex[:8]}@tonle.test", rbac.ANALYST)
    r = await report(people, "WIN_RATE")
    sub = await people.analyst.make("/subscriptions", report_id=r["id"], user_id=user["id"], cadence="WEEKLY")
    got = Notification.topic == f"report:{sub['id']}"

    async def deliver(days):
        await service.deliver(db, TODAY + timedelta(days=days))
        await db.commit()
        return await count(db, Notification, got)
    assert [await deliver(d) for d in (0, 0, 6, 7)] == [1, 1, 1, 2]
    await db.execute(update(Membership).where(Membership.id == uuid.UUID(member["id"])).values(active=False), execution_options=BULK)
    await db.commit()
    assert await deliver(30) == 2


async def test_ac_151_snapshots_of_another_branch_are_hidden(people, db):
    r = await report(people, "WIN_RATE")
    sid = (await people.analyst.make(f"/reports/{r['id']}/snapshot", 200))["snapshot_id"]
    other = await people.seller_sr.get(f"/snapshots/{sid}")
    assert other.status_code == 404 and other.json()["error"]["details"] is None
    assert (await people.seller.get(f"/snapshots/{sid}")).status_code == 404
    assert await count(db, Snapshot, Snapshot.id == uuid.UUID(sid)) == 1


async def test_ac_153_and_154_one_quota_per_seller_currency_and_month(people, db, rep):
    body = {"owner_id": str(rep[0]), "period": "2026-12-01", "quota": "500", "currency": "USD"}
    before = await count(db, SalesTarget)
    for name in body:
        assert (await people.manager.post("/targets-sales", {k: v for k, v in body.items() if k != name})).status_code == 422
    for extra in ({"owner_id": people.agent.user_id}, {"quota": "0"}, {"currency": "EUR"}):
        assert (await people.manager.post("/targets-sales", {**body, **extra})).status_code == 422
    assert await count(db, SalesTarget) == before
    await people.manager.make("/targets-sales", **body)
    assert code(await people.manager.post("/targets-sales", {**body, "period": "2026-12-24"})) == "DUPLICATE_TARGET"
    await people.manager.make("/targets-sales", **{**body, "currency": "KHR"})
    await people.manager.make("/targets-sales", **{**body, "period": "2027-01-15"})


async def test_quota_attainment_divides_won_by_quota(people, db, rep):
    await people.manager.make("/targets-sales", owner_id=str(rep[0]), period=TODAY.isoformat(), quota="400", currency="USD")
    await deals(db, *rep, "WON", "WON", "LOST", "OPEN", amount=150)
    r = await report(people, "QUOTA_ATTAINMENT", owner_id=str(rep[0]), period="THIS_MONTH")
    assert (await run(people.manager, r))["totals"][0]["value"] == "75"
    await deals(db, *rep, "WON", amount=9, currency="KHR")
    khr = next(t for t in (await run(people.manager, r))["totals"] if t["currency"] == "KHR")
    assert khr["value"] is None  # no quota: undefined, never zero or infinite


async def campaign(db, status="COMPLETED"):
    c = (await db.execute(select(Campaign).where(Campaign.status == "COMPLETED").limit(1))).scalar_one()
    new = Campaign(branch_id=c.branch_id, doc_no=uuid.uuid4().hex, doc_date=TODAY, status=status, segment_id=c.segment_id, template_id=c.template_id, launch_at=utc_now(), budget=0)
    db.add(new)
    await db.commit()
    return str(new.id)


async def test_ac_155_and_156_credit_stays_within_100_percent(people, db):
    deal = await new_deal(people, "Credit")
    a, b, c = [await campaign(db) for _ in range(3)]
    body = {"opportunity_id": deal["id"], "campaign_id": a, "weight": 60}
    before = await count(db, Attribution)
    for name in body:
        assert (await people.analyst.post("/attributions", {k: v for k, v in body.items() if k != name})).status_code == 422
    for extra in ({"weight": 0}, {"weight": 101}, {"campaign_id": await campaign(db, "DRAFT")}, {"opportunity_id": GONE}):
        assert (await people.analyst.post("/attributions", {**body, **extra})).status_code == 422
    assert await count(db, Attribution) == before
    first = await people.analyst.make("/attributions", **body)
    assert code(await people.analyst.post("/attributions", {**body, "campaign_id": b, "weight": 50})) == "CREDIT_EXCEEDED"
    calls = [people.analyst.post("/attributions", {**body, "campaign_id": x, "weight": 40}) for x in (b, c)]
    rs = await asyncio.gather(*calls) if IS_POSTGRES else [await x for x in calls]
    assert sorted(r.status_code for r in rs) == [201, 422]
    assert (await people.analyst.patch(f"/attributions/{first['id']}", {"weight": 61, "row_version": first["row_version"]})).status_code == 422
    assert (await people.analyst.patch(f"/attributions/{first['id']}", {"weight": 20, "row_version": first["row_version"]})).status_code == 200


async def test_analyst_choices_hold_numbers_only(people):
    for path in ("deals", "campaigns"):
        rows = await people.analyst.data(f"/attributions/{path}")
        assert rows and set(rows[0]) == {"id", "doc_no", "status"}
    assert await sign_in("analyst@tonle.test", PASSWORDS["analyst@tonle.test"])
