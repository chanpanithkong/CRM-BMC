"""M09 acceptance: AC-097 to AC-108."""
import asyncio
import uuid
from datetime import timedelta

from sqlalchemy import func, select, text, update

from app.core import rbac
from app.core.database import AsyncSessionLocal
from app.models.access import Membership, User
from app.models.accounts import Contact
from app.models.base import utc_now
from app.models.platform import Notification
from app.models.support import Case, CaseMessage, Escalation, Queue, Reply, Target
from app.services import contacts, privacy, support
from tests.conftest import IS_POSTGRES, code, count, new_member, tenant_session
from tests.sales import customer
from tests.service import act, post, refused  # noqa: F401

GONE = str(uuid.uuid4())
BULK = {"synchronize_session": False}


async def queue(people, owner=None, minutes=60):
    q = await people.agent.make("/queues", label=uuid.uuid4().hex, owner_id=owner or people.agent.user_id)
    await people.agent.make("/targets", queue_id=q["id"], priority="HIGH", minutes=minutes)
    return q


async def new_case(people, name, q=None, email=None, by=None, **extra):
    _, contact = await customer(people, name, email=email)
    body = {"contact_id": contact["id"], "queue_id": (q or await queue(people))["id"], "priority": "HIGH", "subject": f"{name} needs help"}
    return await (by or people.agent).make("/cases", **{**body, **extra})


async def backdate(case, minutes):
    async with AsyncSessionLocal() as s:
        db = await tenant_session(s)
        row = (await db.execute(select(Case).where(Case.id == uuid.UUID(case["id"])))).scalar_one()
        shift = timedelta(minutes=minutes)
        row.created_at, row.due_at = row.created_at - shift, row.due_at - shift if row.due_at else None
        await db.commit()


async def late_case(people, name):
    """One case with a reply and an escalation."""
    case = await new_case(people, name)
    await backdate(case, 61)
    await act(people.agent, "cases", case, "escalate")
    await reply(people, case, "On it")
    return case


async def reply(people, case, message, visibility="PUBLIC", by=None, status=201):
    by = by or people.agent
    return await by.make("/replies", status, case_id=case["id"], author_id=by.user_id, message=message, visibility=visibility)


async def test_ac_097_a_private_note_does_not_stop_the_clock(people, db):
    case = await new_case(people, "Clock")
    assert case["target_minutes"] == 60 and case["assignee_id"] == people.agent.user_id
    await reply(people, case, "Looks like the router", "PRIVATE")
    start = utc_now().fromisoformat(case["created_at"])
    cid = uuid.UUID(case["id"])
    assert await support.escalate(db, cid, start + timedelta(minutes=59, seconds=59)) == 0
    assert await support.escalate(db, cid, start + timedelta(minutes=60)) == 1
    await db.commit()
    row = (await db.execute(select(Escalation).where(Escalation.case_id == cid))).scalar_one()
    assert (row.level, row.due_at) == (1, start + timedelta(minutes=60))
    told = set((await db.execute(select(Notification.user_id).where(Notification.topic == f"escalation:{cid}:1"))).scalars())
    assert {uuid.UUID(people.agent.user_id), uuid.UUID(people.manager.user_id)} == told


async def test_ac_108_repeated_checks_create_one_escalation(people, db):
    case = await new_case(people, "Level")
    assert await refused(people.agent, "cases", case, "escalate") == "TOO_EARLY"
    await backdate(case, 61)

    async def check():
        async with AsyncSessionLocal() as s:
            mine = await tenant_session(s)
            done = await support.escalate(mine, uuid.UUID(case["id"]))
            await mine.commit()
            return done
    out = await asyncio.gather(check(), check()) if IS_POSTGRES else [await check(), await check()]
    assert sorted(out) == [0, 1]
    await act(people.agent, "cases", case, "escalate")
    await support.work(db)
    assert await count(db, Escalation, Escalation.case_id == uuid.UUID(case["id"])) == 1
    await backdate(case, 600)
    await support.work(db)
    levels = [e["level"] for e in (await people.agent.data(f"/cases/{case['id']}"))["escalations"]]
    assert levels == [1, 2, 3]


async def test_a_public_reply_stops_the_clock(people, db):
    case = await new_case(people, "Answered")
    await backdate(case, 30)
    await reply(people, case, "Please restart it")
    out = await people.agent.data(f"/cases/{case['id']}")
    assert out["first_reply"] and out["response_minutes"] == 30
    await backdate(case, 500)
    await support.work(db)
    assert await count(db, Escalation, Escalation.case_id == uuid.UUID(case["id"])) == 0
    assert await refused(people.agent, "cases", case, "escalate") == "INVALID_STATE"


async def test_ac_098_retrying_resolution_notifies_once(people, db, post):  # noqa: F811
    case = await new_case(people, "Resolve", email="res@sup.test")
    body = {"row_version": case["row_version"], "resolution_code": "SOLVED"}
    for _ in range(3):
        r = await people.agent.post(f"/cases/{case['id']}/resolve", body)
        assert r.status_code == 200 and r.json()["data"]["status"] == "RESOLVED"
        await support.send_messages(db)
    mine = post.to("res@sup.test")
    assert len(mine) == 2 and "resolved: Solved" in mine[1].body and case["doc_no"] in mine[0].subject
    assert "within 60 minutes" in mine[0].body


async def test_ac_099_case_needs_real_references(people, db):
    _, contact = await customer(people, "Refs")
    body = {"contact_id": contact["id"], "queue_id": (await queue(people))["id"], "priority": "HIGH", "subject": "x"}
    before = await count(db, Case)
    for name in body:
        assert (await people.agent.post("/cases", {k: v for k, v in body.items() if k != name})).status_code == 422
    for extra in ({"contact_id": GONE}, {"queue_id": GONE}, {"priority": "ASAP"}, {"first_reply": utc_now().isoformat()}):
        assert (await people.agent.post("/cases", {**body, **extra})).status_code == 422
    assert await count(db, Case) == before


async def test_ac_100_reopening_keeps_the_messages(people, db):
    case = await new_case(people, "Reopen")
    await reply(people, case, "First")
    await reply(people, case, "Second")
    await act(people.agent, "cases", case, "resolve", resolution_code="SOLVED")
    assert (await people.agent.post(f"/cases/{case['id']}/reopen", {"row_version": 1})).status_code == 422
    out = await act(people.agent, "cases", case, "reopen", reason="It happened again")
    assert out["status"] == "OPEN" and [r["message"] for r in out["replies"]] == ["First", "Second"] and out["resolution_code"] is None
    await act(people.agent, "cases", case, "resolve", resolution_code="WORKAROUND")
    assert await count(db, CaseMessage, CaseMessage.case_id == uuid.UUID(case["id"]), CaseMessage.kind == "RESOLVED") == 2
    await act(people.agent, "cases", case, "close")
    assert await refused(people.agent, "cases", case, "reopen", reason="again") == "INVALID_STATE"
    r = await people.agent.post("/replies", {"case_id": case["id"], "author_id": people.agent.user_id, "message": "x", "visibility": "PUBLIC"})
    assert code(r) == "INVALID_STATE"


async def test_ac_101_and_103_queue_and_target_fields(people, db):
    before = await count(db, Queue), await count(db, Target)
    assert (await people.agent.post("/queues", {"owner_id": people.agent.user_id})).status_code == 422
    assert code(await people.agent.post("/queues", {"label": "x", "owner_id": people.seller.user_id})) == "INELIGIBLE_OWNER"
    assert (await people.agent.post("/targets", {"priority": "LOW", "minutes": 5})).status_code == 422
    assert (before[0], before[1]) == (await count(db, Queue), await count(db, Target))


async def test_ac_104_minutes_must_be_positive_and_unique(people):
    q = await queue(people)
    for minutes in (0, -5, 1.5):
        assert (await people.agent.post("/targets", {"queue_id": q["id"], "priority": "LOW", "minutes": minutes})).status_code == 422
    assert code(await people.agent.post("/targets", {"queue_id": q["id"], "priority": "HIGH", "minutes": 9})) == "DUPLICATE_TARGET"


async def test_ac_102_an_unavailable_owner_leaves_a_visible_case(people, db):
    user, member = await new_member(people, f"{uuid.uuid4().hex[:8]}@tonle.test", rbac.AGENT)
    q = await queue(people, user["id"])
    first = await new_case(people, "Before Leave", q)
    assert first["assignee_id"] == user["id"]
    assert (await people.agent.get(f"/cases/{first['id']}")).status_code == 404  # someone else's work
    await db.execute(update(Membership).where(Membership.id == uuid.UUID(member["id"])).values(active=False), execution_options=BULK)
    await db.commit()
    second = await new_case(people, "After Leave", q)
    assert second["assignee_id"] is None
    assert second["id"] in {c["id"] for c in await people.agent.data("/cases?filter=unassigned:true")}
    await support.work(db)
    assert (await people.agent.data(f"/cases/{first['id']}"))["assignee_id"] is None
    await reply(people, second, "I can take this")
    assert (await people.agent.data(f"/cases/{second['id']}"))["assignee_id"] == people.agent.user_id
    fresh = await people.agent.data(f"/queues/{q['id']}")
    assert not fresh["owner_available"]
    await people.agent.patch(f"/queues/{q['id']}", {"owner_id": people.agent.user_id, "row_version": fresh["row_version"]})
    assert (await people.agent.data(f"/cases/{first['id']}"))["assignee_id"] == people.agent.user_id


async def test_ac_105_replies_are_signed_by_their_author(people, db):
    case = await new_case(people, "Author")
    body = {"case_id": case["id"], "author_id": people.agent.user_id, "message": "x", "visibility": "PUBLIC"}
    before = await count(db, Reply)
    for name in body:
        assert (await people.agent.post("/replies", {k: v for k, v in body.items() if k != name})).status_code == 422
    for extra in ({"author_id": people.manager.user_id}, {"case_id": GONE}, {"message": "  "}, {"visibility": "ALL"}):
        assert (await people.agent.post("/replies", {**body, **extra})).status_code == 422
    assert await count(db, Reply) == before


async def test_ac_106_only_the_public_entry_is_delivered(people, db, post):  # noqa: F811
    case = await new_case(people, "Thread", email="thread@sup.test")
    for message, visibility in (("secret one", "PRIVATE"), ("hello there", "PUBLIC"), ("secret two", "PRIVATE")):
        await reply(people, case, message, visibility)
    await support.send_messages(db)
    bodies = [m.body for m in post.to("thread@sup.test")]
    assert len([b for b in bodies if "hello there" in b]) == 1 and not [b for b in bodies if "secret" in b]
    assert [r["message"] for r in await people.agent.data(f"/cases/{case['id']}/thread")] == ["hello there"]


async def test_priority_and_queue_changes_move_the_deadline(people):
    case = await new_case(people, "Move")
    quick = await queue(people, minutes=5)
    out = (await people.agent.patch(f"/cases/{case['id']}", {"queue_id": quick["id"], "row_version": case["row_version"]})).json()["data"]
    assert out["target_minutes"] == 5 and out["queue_label"] == quick["label"]
    out = (await people.agent.patch(f"/cases/{case['id']}", {"priority": "LOW", "row_version": out["row_version"]})).json()["data"]
    assert out["due_at"] is None  # no target was set for this priority


async def test_scope_managers_watch_and_others_cannot_open(people):
    case = await new_case(people, "Scope")
    assert (await people.manager.get(f"/cases/{case['id']}")).status_code == 200
    for who in ("seller", "marketer", "analyst", "admin"):
        assert (await getattr(people, who).get(f"/cases/{case['id']}")).status_code == 403


async def test_reply_text_is_unreadable_at_rest_and_gone_after_erasure(people, db):
    case = await new_case(people, "Erase")
    await reply(people, case, "My passport is N123")
    raw = (await db.execute(text("SELECT message FROM replies ORDER BY created_at DESC LIMIT 1"))).scalar_one()
    assert "passport" not in raw
    contact = (await db.execute(select(Contact).where(Contact.id == uuid.UUID(case["contact_id"])))).scalar_one()
    assert await contacts.activity_count(db, contact.id) == 1
    await privacy.erase_contact(db, contact.id)
    await db.commit()
    out = await people.agent.data(f"/cases/{case['id']}")
    assert out["subject"] == "Erased" and [r["message"] for r in out["replies"]] == ["Erased"]


async def test_messages_wait_for_a_service_but_not_for_ever(people, db, request):
    case = await new_case(people, "Old News", email="old@sup.test")
    cid = uuid.UUID(case["id"])
    assert await support.send_messages(db) == 0
    await db.execute(update(CaseMessage).where(CaseMessage.case_id == cid).values(created_at=utc_now() - timedelta(days=3)), execution_options=BULK)
    await db.commit()
    double = request.getfixturevalue("post")
    await support.send_messages(db)
    assert not double.to("old@sup.test")
    assert (await db.execute(select(CaseMessage.last_error).where(CaseMessage.case_id == cid))).scalar_one() == "TOO_LATE"
    assert (await db.execute(select(func.count(User.id)))).scalar_one()
