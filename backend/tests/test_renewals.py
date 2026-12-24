"""M10 acceptance: AC-109 to AC-120."""
import asyncio
import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import select, update

from app.models.access import Branch
from app.models.governance import AuditEvent
from app.models.platform import Notification
from app.models.renewals import Agreement, AgreementMilestone, Handoff, Renewal, Survey
from app.models.sales import Opportunity
from app.models.support import Case
from app.services import renewals as service
from app.services.numbering import local_today
from tests.conftest import IS_POSTGRES, code, count
from tests.sales import SIGNED, issued, new_deal, quote_act
from tests.service import act, refused

GONE = str(uuid.uuid4())
BULK = {"synchronize_session": False}
TODAY = local_today()


def day(n):
    return (TODAY + timedelta(days=n)).isoformat()


async def draft(people, name, won=True, starts=-300, ends=20, amount="1200", **deal_extra):
    deal = await new_deal(people, name, **deal_extra)
    if won:
        await quote_act(people.seller, await issued(people, deal), "accept", **SIGNED)
        await act(people.seller, "opportunities", deal, "win")
    return await people.seller.make("/agreements", opportunity_id=deal["id"], starts=day(starts), ends=day(ends), annual_amount=amount)


async def active(people, name, **kw):
    a = await draft(people, name, **kw)
    q = next(x for x in await people.seller.data("/agreements/queues") if x["label"] == "Training support")
    return await act(people.seller, "agreements", a, "activate", queue_id=q["id"])


async def make_renewal(people, agreement_id):
    return await act(people.seller, "agreements", {"id": agreement_id}, "renew")


async def test_ac_109_one_deal_on_the_notice_date(people, db):
    a = await active(people, "January", ends=400)
    aid = uuid.UUID(a["id"])
    await db.execute(update(Agreement).where(Agreement.id == aid).values(ends=date(2027, 1, 31), starts=date(2026, 2, 1)), execution_options=BULK)
    await db.commit()
    await service.daily(db, date(2026, 12, 31))
    await db.commit()
    assert await count(db, Renewal, Renewal.agreement_id == aid) == 0
    for d in (date(2027, 1, 1), date(2027, 1, 1), date(2027, 1, 2)):
        await service.daily(db, d)
        await db.commit()
    row = (await db.execute(select(Renewal).where(Renewal.agreement_id == aid))).scalar_one()
    deal = (await db.execute(select(Opportunity).where(Opportunity.id == row.opportunity_id))).scalar_one()
    assert row.cycle == deal.close_date == date(2027, 1, 31) and deal.status == "OPEN" and deal.amount == 1200
    assert deal.owner_id == uuid.UUID(people.seller.user_id)
    event = (await db.execute(select(AuditEvent).where(AuditEvent.object_ref == f"agreements:{aid}", AuditEvent.action == "renew"))).scalar_one()
    assert event.role_code == "SYSTEM"


async def test_ac_116_renew_twice_returns_the_same_deal(people, db):
    early = await active(people, "Too Early", ends=200)
    assert await refused(people.seller, "agreements", early, "renew") == "TOO_EARLY"
    a = await active(people, "Twice")
    body = {"row_version": a["row_version"]}
    calls = [people.seller.post(f"/agreements/{a['id']}/renew", body) for _ in range(3)]
    rs = await asyncio.gather(*calls) if IS_POSTGRES else [await c for c in calls]
    assert {r.status_code for r in rs} == {200}
    assert len({r.json()["data"]["renewal"]["opportunity_id"] for r in rs}) == 1
    assert await count(db, Renewal, Renewal.agreement_id == uuid.UUID(a["id"])) == 1


async def test_ac_110_dates_and_a_won_deal_are_required(people, db):
    deal = await new_deal(people, "Backwards")
    r = await people.seller.post("/agreements", {"opportunity_id": deal["id"], "starts": day(0), "ends": day(-1), "annual_amount": "1"})
    assert r.status_code == 422 and await count(db, Agreement, Agreement.opportunity_id == uuid.UUID(deal["id"])) == 0
    a = await draft(people, "Not Won", won=False)
    q = (await people.seller.data("/agreements/queues"))[0]
    assert await refused(people.seller, "agreements", a, "activate", queue_id=q["id"]) == "DEAL_NOT_WON"
    old = await draft(people, "Already Over", ends=-1)
    assert await refused(people.seller, "agreements", old, "activate", queue_id=q["id"]) == "INVALID_DATES"
    good = await draft(people, "Bad Queue")
    r = await people.seller.post(f"/agreements/{good['id']}/activate", {"row_version": good["row_version"], "queue_id": GONE})
    assert r.status_code == 422 and (await people.seller.data(f"/agreements/{good['id']}"))["status"] == "DRAFT"


async def test_ac_111_agreement_fields_and_one_per_deal(people, db):
    a = await draft(people, "Fields")
    body = {"opportunity_id": a["opportunity_id"], "starts": day(0), "ends": day(9), "annual_amount": "5"}
    before = await count(db, Agreement)
    for name in body:
        assert (await people.seller.post("/agreements", {k: v for k, v in body.items() if k != name})).status_code == 422
    assert (await people.seller.post("/agreements", {**body, "opportunity_id": GONE})).status_code == 422
    assert code(await people.seller.post("/agreements", body)) == "DUPLICATE_AGREEMENT"
    assert await count(db, Agreement) == before


async def test_ac_112_amount_does_not_follow_the_forecast(people):
    deal = await new_deal(people, "Forecast", amount="900", probability=60)
    a = await people.seller.make("/agreements", opportunity_id=deal["id"], starts=day(0), ends=day(300), annual_amount="900")
    r = await people.seller.patch(f"/opportunities/{deal['id']}", {"probability": 10, "amount": "100", "row_version": deal["row_version"]})
    assert r.status_code == 200
    assert (await people.seller.data(f"/agreements/{a['id']}"))["annual_amount"] == "900"


async def test_ac_113_and_114_milestones(people, db):
    a = await active(people, "Milestone")
    body = {"agreement_id": a["id"], "due_on": day(0), "owner_id": people.seller.user_id}
    before = await count(db, AgreementMilestone)
    for name in body:
        assert (await people.seller.post("/milestones", {k: v for k, v in body.items() if k != name})).status_code == 422
    assert code(await people.seller.post("/milestones", {**body, "owner_id": people.agent.user_id})) == "INELIGIBLE_OWNER"
    assert await count(db, AgreementMilestone) == before
    m = await people.seller.make("/milestones", **body)
    for _ in range(3):
        await service.announce_milestones(db)
    topic = Notification.topic == f"milestone:{m['id']}"
    assert await count(db, Notification, topic) == 1
    m = await people.seller.data(f"/milestones/{m['id']}")
    r = await people.seller.patch(f"/milestones/{m['id']}", {"due_on": day(3), "row_version": m["row_version"]})
    assert r.json()["data"]["notified_at"] is None
    await service.announce_milestones(db)
    assert await count(db, Notification, topic) == 1
    await service.announce_milestones(db, TODAY + timedelta(days=3))
    assert await count(db, Notification, topic) == 2


async def test_ac_117_and_118_surveys(people, db):
    a = await active(people, "Survey")
    body = {"agreement_id": a["id"], "rating": 5, "comment": "Great"}
    before = await count(db, Survey)
    for name in body:
        assert (await people.seller.post("/surveys", {k: v for k, v in body.items() if k != name})).status_code == 422
    for rating in (6, 0, -1, 4.5):
        assert (await people.seller.post("/surveys", {**body, "rating": rating})).status_code == 422
    assert await count(db, Survey) == before
    assert (await people.seller.make("/surveys", **body))["agreement_no"] == a["doc_no"]
    fresh = await draft(people, "Survey Early")
    assert code(await people.seller.post("/surveys", {**body, "agreement_id": fresh["id"]})) == "INVALID_STATE"


async def test_ac_120_onboarding_is_acknowledged_once_by_the_agent(people, db):
    a = await active(people, "Onboard")
    handoff = a["handoff"]
    assert not handoff["acknowledged"] and handoff["agent_id"] == people.agent.user_id
    case = await people.agent.data(f"/cases/{handoff['case_id']}")
    assert case["handoff"] == {"id": handoff["id"], "acknowledged": False, "acknowledged_at": None, "mine": True} and not case["messages"]
    assert await refused(people.manager, "cases", case, "acknowledge") == "NOT_ASSIGNED"
    first = await act(people.agent, "cases", case, "acknowledge")
    again = await act(people.agent, "cases", case, "acknowledge")
    assert first["handoff"] == again["handoff"] and first["handoff"]["acknowledged"]
    assert await count(db, Handoff, Handoff.agreement_id == uuid.UUID(a["id"])) == 1
    assert (await people.seller.data(f"/handoffs/{handoff['id']}"))["acknowledged"]
    assert await count(db, Case, Case.id == uuid.UUID(case["id"])) == 1


@pytest.mark.parametrize("path", ["agreements", "milestones", "renewals", "surveys", "handoffs"])
async def test_ac_115_and_119_another_branch_sees_nothing(people, path):
    if path == "renewals" and not await people.seller.data("/renewals"):
        await make_renewal(people, (await active(people, "Hidden"))["id"])
    row = (await people.seller.data(f"/{path}"))[0]
    r = await people.seller_sr.get(f"/{path}/{row['id']}")
    assert r.status_code == 404 and r.json()["error"]["details"] is None
    assert (await people.agent.get(f"/{path}/{row['id']}")).status_code == 403


async def test_agreements_expire_after_their_last_day(people, db):
    a = await active(people, "Ends", ends=5)
    aid = uuid.UUID(a["id"])
    for days, status in ((5, "ACTIVE"), (6, "EXPIRED")):
        await service.daily(db, TODAY + timedelta(days=days))
        await db.commit()
        assert (await people.seller.data(f"/agreements/{aid}"))["status"] == status
    assert await count(db, Renewal, Renewal.agreement_id == aid) == 1


async def test_notice_period_is_set_per_branch(people, db):
    a = await active(people, "Longer Notice", ends=50)
    assert not a["can_renew"]
    pp = next(b for b in await people.admin.data("/branches") if b["branch_code"] == "PP")
    r = await people.admin.patch(f"/branches/{pp['id']}", {"renewal_notice_days": 60, "row_version": pp["row_version"]})
    assert r.status_code == 200
    try:
        assert (await people.seller.data(f"/agreements/{a['id']}"))["can_renew"]
        assert (await people.admin.patch(f"/branches/{pp['id']}", {"renewal_notice_days": 0, "row_version": pp["row_version"] + 1})).status_code == 422
    finally:
        await db.execute(update(Branch).where(Branch.id == uuid.UUID(pp["id"])).values(renewal_notice_days=30), execution_options=BULK)
        await db.commit()


async def test_active_agreements_are_read_only(people):
    a = await active(people, "Locked")
    r = await people.seller.patch(f"/agreements/{a['id']}", {"annual_amount": "1", "row_version": a["row_version"]})
    assert r.status_code == 409
