"""M08 acceptance: AC-085 to AC-096."""
import asyncio
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.core import rbac
from app.core.database import AsyncSessionLocal
from app.models.base import utc_now
from app.models.campaigns import Campaign, Recipient, Response, Segment, Template
from app.models.governance import AuditEvent
from app.models.privacy import Preference, Withdrawal
from app.services import campaigns as service, messaging, worker
from tests.conftest import API, IS_POSTGRES, count, tenant_session
from tests.sales import at
from tests.service import act, audience, post, refused  # noqa: F401

GONE = str(uuid.uuid4())


async def template(people, body="Hello {{full_name}} of {{account_name}}", subject="News", locale="en"):
    return await people.marketer.make("/templates", locale=locale, subject=subject, body=body)


async def segment(people, *rules):
    return await people.marketer.make("/segments", label=uuid.uuid4().hex, filter_json={"rules": list(rules)})


async def draft(people, account, **extra):
    s = await segment(people, {"field": "account_id", "op": "eq", "value": str(account.id)})
    body = {"segment_id": s["id"], "template_id": (await template(people))["id"], "launch_at": at(hours=1), "budget": "10"}
    return await people.marketer.make("/campaigns", **{**body, **extra})


async def scheduled(people, account, **extra):
    return await act(people.marketer, "campaigns", await draft(people, account, **extra), "schedule")


async def make_due(db, campaign, ago=timedelta(minutes=1)):
    await db.execute(update(Campaign).where(Campaign.id == uuid.UUID(campaign["id"])).values(launch_at=utc_now() - ago), execution_options={"synchronize_session": False})
    await db.commit()


async def states(db, campaign):
    rows = (await db.execute(select(Recipient.delivery_state).where(Recipient.campaign_id == uuid.UUID(campaign["id"])))).scalars().all()
    return {s: rows.count(s) for s in set(rows)}


async def withdraw(db, channel):
    p = (await db.execute(select(Preference).where(Preference.channel_id == channel.id))).scalar_one()
    p.decision, p.effective = "WITHDRAWN", utc_now()
    db.add(Withdrawal(preference_id=p.id, received=utc_now(), origin="phone"))
    await db.commit()


async def test_ac_085_withdrawals_after_scheduling_are_never_sent(people, db, post):  # noqa: F811
    account, channels = await audience(db, people, "Hundred", 100)
    c = await scheduled(people, account)
    assert c["counts"]["planned"] == 100 and c["audience"]["recipients"] == 100
    for ch in channels[:12]:
        await withdraw(db, ch)
    await make_due(db, c)
    await service.work(db)
    assert len(post.sent) == 88 and not {ch.address for ch in channels[:12]} & {m.address for m in post.sent}
    out = await people.marketer.data(f"/campaigns/{c['id']}")
    assert out["status"] == "COMPLETED" and out["counts"]["held_back"] == 12 and out["counts"]["attempted"] == 88
    await service.work(db)
    assert len(post.sent) == 88


async def test_ac_086_one_mailbox_gets_one_message(people, db, post):  # noqa: F811
    account, _ = await audience(db, people, "Shared Box", 3, address="shared@reach.test")
    c = await scheduled(people, account)
    assert c["audience"] == {"matched": 3, "duplicates": 2, "without_permission": 0, "recipients": 1}
    await make_due(db, c)
    await service.work(db)
    assert len(post.to("shared@reach.test")) == 1


async def test_ac_087_and_089_missing_values_are_refused(people, db):
    account, _ = await audience(db, people, "Missing", 1)
    good = await draft(people, account)
    body = {k: good[k] for k in ("segment_id", "template_id", "budget")} | {"launch_at": at(hours=1)}
    before = await count(db, Campaign)
    for name in body:
        assert (await people.marketer.post("/campaigns", {k: v for k, v in body.items() if k != name})).status_code == 422
    for extra in ({"segment_id": GONE}, {"template_id": GONE}, {"launch_at": at(minutes=-1)}, {"budget": "-1"}):
        assert (await people.marketer.post("/campaigns", {**body, **extra})).status_code == 422
    assert await count(db, Campaign) == before
    segments = await count(db, Segment)
    assert (await people.marketer.post("/segments", {"filter_json": {"rules": []}})).status_code == 422
    assert await count(db, Segment) == segments


async def test_ac_088_one_minute_early_sends_nothing(people, db, post):  # noqa: F811
    account, _ = await audience(db, people, "Early", 2)
    c = await scheduled(people, account)
    await make_due(db, c, ago=timedelta(minutes=-1))
    assert await refused(people.marketer, "campaigns", c, "launch") == "TOO_EARLY"
    await service.work(db)
    assert not post.sent and await states(db, c) == {"PENDING": 2}
    await make_due(db, c)
    assert (await act(people.marketer, "campaigns", c, "launch"))["status"] == "RUNNING"
    await service.work(db)
    assert len(post.sent) == 2


@pytest.mark.parametrize("rule", [
    {"field": "password_hash", "op": "eq", "value": "x"}, {"field": "province", "op": "like", "value": "x"}, {"field": "medium", "op": "eq", "value": "fax"},
    {"field": "province", "op": "in", "value": "x"}, {"field": "province", "op": "eq", "value": ["x"]}, {"field": "account_id", "op": "eq", "value": "nope"},
    {"field": "account_id", "op": "eq", "value": GONE}, {"field": "province", "op": "eq", "value": "x", "sql": "1=1"},
])
async def test_ac_090_unknown_filters_are_refused(people, rule):
    assert (await people.marketer.post("/segments", {"label": "bad", "filter_json": {"rules": [rule]}})).status_code == 422


async def test_segment_rules_narrow_the_audience(people, db):
    account, _ = await audience(db, people, "Kampot", 2)
    await audience(db, people, "Kep Town", 1)
    await audience(db, people, "Kampot", 1, agreed=False)

    async def reach(*rules):
        return await people.marketer.data(f"/segments/{(await segment(people, *rules))['id']}/preview")
    one = await reach({"field": "province", "op": "eq", "value": "kampot"})
    assert (one["matched"], one["without_permission"], one["recipients"]) == (3, 1, 2)
    assert all("•••" in s["address"] for s in one["sample"])
    both = await reach({"field": "province", "op": "in", "value": ["Kampot", "Kep Town"]})
    assert both["recipients"] == 3
    assert (await reach({"field": "province", "op": "eq", "value": "Kampot"}, {"field": "medium", "op": "ne", "value": "email"}))["recipients"] == 0


async def test_ac_091_template_needs_every_field(people, db):
    before = await count(db, Template)
    for body in ({"subject": "a", "body": "b"}, {"locale": "fr", "subject": "a", "body": "b"}, {"locale": "en", "subject": "a\nBcc: x@y.test", "body": "b"}):
        assert (await people.marketer.post("/templates", body)).status_code == 422
    assert await count(db, Template) == before


async def test_ac_092_unresolved_placeholders_block_release(people, db):
    account, _ = await audience(db, people, "Braces", 1)
    for body in ("Hi {{first_name}}", "Hi {{full_name", "Hi full_name}}", "Hi {{}}"):
        t = await template(people, body)
        assert not t["ready"]
        assert await refused(people.marketer, "campaigns", await draft(people, account, template_id=t["id"]), "schedule") == "UNRESOLVED_VARIABLES"


async def test_ac_094_bounce_and_success_count_one_delivery(people, db, post):  # noqa: F811
    account, (good, bad) = await audience(db, people, "Bounce", 2)
    post.fail[bad.address] = messaging.Bounced("550")
    c = await scheduled(people, account)
    await make_due(db, c)
    await service.work(db)
    row = (await db.execute(select(Recipient).where(Recipient.channel_id == good.id))).scalar_one()
    assert row.delivery_state == "SENT"
    await service.record_response(db, row.id, "evt-1", "DELIVERED")
    await db.commit()
    counts = (await people.marketer.data(f"/campaigns/{c['id']}"))["counts"]
    assert (counts["attempted"], counts["delivered"], counts["bounced"]) == (2, 1, 1)
    again = await draft(people, account)
    preview = await people.marketer.data(f"/segments/{again['segment_id']}/preview")
    assert preview["recipients"] == 1  # a refused address is not tried again


async def test_ac_096_duplicate_events_count_once(people, db, post):  # noqa: F811
    account, _ = await audience(db, people, "Echo", 1)
    c = await scheduled(people, account)
    await make_due(db, c)
    await service.work(db)
    rid = (await db.execute(select(Recipient.id).where(Recipient.campaign_id == uuid.UUID(c["id"])))).scalar_one()

    async def report():
        async with AsyncSessionLocal() as s:
            mine = await tenant_session(s)
            done = await service.record_response(mine, rid, "same-event", "OPENED")
            await mine.commit()
            return done
    out = [await report() for _ in range(3)] if not IS_POSTGRES else await asyncio.gather(*(report() for _ in range(3)))
    assert sorted(out) == [False, False, True] and await count(db, Response, Response.recipient_id == rid) == 1
    assert (await people.marketer.data(f"/campaigns/{c['id']}"))["responses"] == {"OPENED": 1}


async def test_two_workers_never_send_twice(people, db, post):  # noqa: F811
    account, _ = await audience(db, people, "Race", 8)
    c = await scheduled(people, account)
    await make_due(db, c)

    async def run():
        async with AsyncSessionLocal() as s:
            await service.work(await tenant_session(s))
    if IS_POSTGRES:
        await asyncio.gather(run(), run(), run())
    else:  # SQLite has one writer; interleave the claims instead
        await run()
        await run()
    assert len(post.sent) == len({m.address for m in post.sent}) == 8
    assert (await people.marketer.data(f"/campaigns/{c['id']}"))["status"] == "COMPLETED"


async def test_unreachable_service_waits_and_an_uncertain_send_is_not_repeated(people, db, post):  # noqa: F811
    account, (ch,) = await audience(db, people, "Offline", 1)
    c = await scheduled(people, account)
    await make_due(db, c)
    post.fail[ch.address] = messaging.Unavailable("down")
    await service.work(db)
    assert await states(db, c) == {"PENDING": 1}
    values = {"delivery_state": "SENDING", "claimed_at": utc_now() - timedelta(hours=1)}
    await db.execute(update(Recipient).where(Recipient.channel_id == ch.id).values(**values), execution_options={"synchronize_session": False})
    await db.commit()
    post.fail.clear()
    await service.work(db)
    assert await states(db, c) == {"FAILED": 1} and not post.sent


async def test_schedule_fixes_the_message_and_only_the_time_can_change(people, db, post):  # noqa: F811
    account, (ch,) = await audience(db, people, "Fixed", 1)
    c = await scheduled(people, account)
    t = await people.marketer.data(f"/templates/{c['template_id']}")
    await people.marketer.patch(f"/templates/{t['id']}", {"body": "Changed", "row_version": t["row_version"]})
    r = await people.marketer.patch(f"/campaigns/{c['id']}", {"segment_id": c["segment_id"], "row_version": c["row_version"]})
    assert r.status_code == 409
    r = await people.marketer.patch(f"/campaigns/{c['id']}", {"launch_at": at(hours=2), "row_version": c["row_version"]})
    assert r.status_code == 200
    await make_due(db, c)
    await service.work(db)
    (m,) = post.to(ch.address)
    assert m.body.startswith("Hello Fixed 0 of Fixed\n") and "Tonle Training" in m.body and "/unsubscribe#" in m.body


async def test_finish_stops_the_rest(people, db, post):  # noqa: F811
    account, _ = await audience(db, people, "Stop", 3)
    c = await scheduled(people, account)
    assert await refused(people.marketer, "campaigns", c, "finish") == "INVALID_STATE"
    await make_due(db, c)
    await act(people.marketer, "campaigns", c, "launch")
    assert (await act(people.marketer, "campaigns", c, "finish"))["counts"]["held_back"] == 3
    await service.work(db)
    assert not post.sent


async def test_nothing_starts_without_a_service_or_long_after_the_time(people, db, monkeypatch, request):
    account, _ = await audience(db, people, "Quiet", 1)
    c = await scheduled(people, account)
    await make_due(db, c, ago=timedelta(days=2))
    assert await refused(people.marketer, "campaigns", c, "launch") == "NO_MESSAGE_SERVICE"
    service_double = request.getfixturevalue("post")
    await service.work(db)
    assert not service_double.sent and (await people.marketer.data(f"/campaigns/{c['id']}"))["status"] == "SCHEDULED"


async def test_link_in_a_message_stops_promotions(people, db, http, post):  # noqa: F811
    account, (ch,) = await audience(db, people, "Leaving", 1)
    c = await scheduled(people, account)
    await make_due(db, c)
    await service.work(db)
    token = post.sent[0].body.rsplit("#", 1)[1]
    url = f"{API}/unsubscribe"
    for bad in ("", "x", token[:-4] + "AAAA", service.stop_token(uuid.uuid4(), ch.id)):
        assert (await http.post(url, json={"token": bad})).status_code == 422
    assert (await http.get(url)).status_code == 405  # link scanners that only open pages change nothing
    for _ in range(2):
        r = await http.post(url, json={"token": token})
        assert r.status_code == 200 and r.json()["data"]["sender"] == "Tonle Training" and ch.address not in r.text
    p = (await db.execute(select(Preference).where(Preference.channel_id == ch.id).execution_options(populate_existing=True))).scalar_one()
    assert p.decision == "WITHDRAWN" and await count(db, Withdrawal, Withdrawal.preference_id == p.id, Withdrawal.branch_id.is_not(None)) == 1
    event = (await db.execute(select(AuditEvent).where(AuditEvent.object_ref == f"preferences:{p.id}"))).scalar_one()
    assert event.actor_id is None and event.role_code == "SYSTEM"
    assert await refused(people.marketer, "campaigns", await draft(people, account), "schedule") == "NO_RECIPIENTS"


async def test_only_the_campaign_team_sees_campaigns(people, db):
    account, _ = await audience(db, people, "Private", 1)
    c = await scheduled(people, account)
    for who in ("seller", "manager", "agent", "analyst", "admin"):
        assert (await getattr(people, who).get(f"/campaigns/{c['id']}")).status_code == 403
    rows = await people.marketer.data(f"/recipients?filter=campaign_id:{c['id']}")
    assert "•••" in rows[0]["address"] and "address_hash" not in rows[0]
    assert not rbac.is_allowed(rbac.MARKETER, "mkt", "export")


async def test_worker_runs_every_job_even_when_one_fails(database, monkeypatch):
    ran = []

    async def broken(db):
        raise RuntimeError("no")

    async def fine(db):
        ran.append(1)
    monkeypatch.setattr(worker, "JOBS", {"a": broken, "b": fine})
    await worker.run_frequent_jobs()
    assert len(ran) == 2  # one per workspace
