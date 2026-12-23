"""M05 acceptance: AC-049 to AC-060."""
import asyncio
import uuid
from datetime import datetime, timedelta

import pytest

from app.core.database import AsyncSessionLocal
from app.models.accounts import Call
from app.models.base import utc_now
from app.models.platform import Notification
from app.models.sales import Meeting, Note, Reminder, Task
from app.services.reminders import dispatch, external_notes
from tests.conftest import code, count, tenant_session
from tests.sales import at, customer
from tests.test_accounts import merge, new_contact

GONE = str(uuid.uuid4())
DAY = (utc_now() + timedelta(days=3)).date()


def clock(hhmm: str) -> str:
    return f"{DAY}T{hhmm}:00+07:00"


def same(a: str, b: str) -> bool:
    return datetime.fromisoformat(a) == datetime.fromisoformat(b)


async def new_task(people, name, due=None, **extra):
    _, contact = await customer(people, name)
    body = {"owner_id": people.seller.user_id, "contact_id": contact["id"], "subject": f"Call {name}", "due": due or clock("10:00")}
    return await people.seller.make("/tasks", **{**body, **extra})


async def remind(people, task, fire_at, **extra):
    return await people.seller.make("/reminders", task_id=task["id"], fire_at=fire_at, **{"recipient_id": people.seller.user_id, **extra})


async def test_ac_049_completing_once_cancels_reminders(people):
    task = await new_task(people, "Finish")
    for t in ("09:00", "09:30"):
        await remind(people, task, clock(t))
    rs = await asyncio.gather(*(people.seller.post(f"/tasks/{task['id']}/complete", {"row_version": task["row_version"]}) for _ in range(3)))
    assert sorted(r.status_code for r in rs) == [200, 409, 409], [r.text for r in rs]
    done = await people.seller.data(f"/tasks/{task['id']}")
    assert done["status"] == "COMPLETED" and [r["state"] for r in done["reminders"]] == ["CANCELLED"] * 2
    assert [e["action"] for e in await people.seller.data(f"/tasks/{task['id']}/history")].count("complete") == 1
    r = await people.seller.post("/reminders", {"task_id": task["id"], "fire_at": clock("09:45"), "recipient_id": people.seller.user_id})
    assert r.status_code == 409 and code(r) == "INVALID_STATE"
    assert (await people.seller.post(f"/tasks/{task['id']}/reschedule", {"row_version": done["row_version"], "due": clock("12:00")})).status_code == 409


async def test_ac_050_reschedule_moves_reminders(people):
    task = await new_task(people, "Shift")
    await remind(people, task, clock("09:45"))
    out = await people.seller.make(f"/tasks/{task['id']}/reschedule", 200, row_version=task["row_version"], due=clock("11:30"))
    assert same(out["due"], clock("11:30")) and same(out["reminders"][0]["fire_at"], clock("11:15"))


@pytest.mark.parametrize("due,expected", [("11:00", ("09:00", "10:00", "11:00")), ("09:00", ("07:00", "08:00", "09:00"))])
async def test_evenly_spaced_reminders_do_not_collide(people, due, expected):
    task = await new_task(people, f"Series {due[:2]}")
    for t in ("08:00", "09:00", "10:00"):
        await remind(people, task, clock(t))
    out = await people.seller.make(f"/tasks/{task['id']}/reschedule", 200, row_version=task["row_version"], due=clock(due))
    assert all(same(r["fire_at"], clock(t)) for r, t in zip(out["reminders"], expected))


async def test_due_changes_only_through_reschedule(people):
    task = await new_task(people, "Patch")
    assert (await people.seller.patch(f"/tasks/{task['id']}", {"due": clock("12:00"), "row_version": task["row_version"]})).status_code == 422
    assert (await people.seller.post(f"/tasks/{task['id']}/reschedule", {"row_version": task["row_version"], "due": "2027-01-01T10:00:00"})).status_code == 422
    assert (await people.seller.post(f"/tasks/{task['id']}/reschedule", {"row_version": 99, "due": clock("12:00")})).status_code == 409


@pytest.mark.parametrize("path,model,missing,body", [
    ("tasks", Task, "owner_id", {"subject": "x", "due": clock("10:00")}),  # AC-051
    ("calls", Call, "contact_id", {"duration_seconds": 1, "outcome": "ANSWERED"}),  # AC-053
    ("meetings", Meeting, "contact_id", {"starts": clock("10:00"), "ends": clock("11:00")}),  # AC-055
    ("reminders", Reminder, "task_id", {"fire_at": clock("10:00"), "recipient_id": GONE}),  # AC-057
    ("notes", Note, "contact_id", {"body": "x", "visibility": "INTERNAL"}),  # AC-059
])
async def test_ac_051_053_055_057_059_required_fields(people, db, path, model, missing, body):
    if path == "tasks":
        body = {**body, "contact_id": (await customer(people, "Needs Owner"))[1]["id"]}
    before = await count(db, model)
    for extra in ({}, {missing: GONE}):
        r = await people.seller.post(f"/{path}", {**body, **extra})
        assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == missing
    assert await count(db, model) == before


async def test_ac_052_queue_is_ordered_by_due(people):
    later, sooner = await new_task(people, "Ten", clock("10:00")), await new_task(people, "Nine", clock("09:00"))
    queue = [t["id"] for t in await people.seller.data(f"/tasks?filter=status:OPEN&filter=owner_id:{people.seller.user_id}&page_size=100")]
    assert queue.index(sooner["id"]) < queue.index(later["id"])


async def test_overdue_filter(people, db):
    task = await new_task(people, "Late", at(hours=-1))
    late = await people.seller.data("/tasks?filter=overdue:true")
    assert task["overdue"] and task["id"] in [t["id"] for t in late] and all(t["overdue"] for t in late)
    assert task["id"] not in [t["id"] for t in await people.seller.data("/tasks?filter=overdue:false&page_size=100")]


async def test_ac_054_negative_duration(people, db):
    _, contact = await customer(people, "Clock")
    before = await count(db, Call)
    r = await people.seller.post("/calls", {"contact_id": contact["id"], "duration_seconds": -1, "outcome": "ANSWERED"})
    assert r.status_code == 422 and await count(db, Call) == before
    assert (await people.seller.make("/calls", contact_id=contact["id"], duration_seconds=0, outcome="NO_ANSWER"))["caller_name"] == "Chan Sreyneang"


async def test_ac_056_meeting_must_end_after_it_starts(people, db):
    _, contact = await customer(people, "Room")
    before = await count(db, Meeting)
    for end in ("10:00", "09:59"):
        r = await people.seller.post("/meetings", {"contact_id": contact["id"], "starts": clock("10:00"), "ends": clock(end)})
        assert r.status_code == 422 and code(r) == "INVALID_INTERVAL"
    assert await count(db, Meeting) == before
    m = await people.seller.make("/meetings", contact_id=contact["id"], starts=clock("10:00"), ends=clock("11:00"))
    r = await people.seller.patch(f"/meetings/{m['id']}", {"starts": clock("11:00"), "row_version": m["row_version"]})
    assert r.status_code == 422 and code(r) == "INVALID_INTERVAL"


async def test_ac_058_two_workers_send_one_message(people, db):
    task = await new_task(people, "Ping")
    body = {"task_id": task["id"], "fire_at": clock("09:45"), "recipient_id": people.seller.user_id}
    row = await people.seller.make("/reminders", **body)
    r = await people.seller.post("/reminders", body)
    assert r.status_code == 409 and code(r) == "DUPLICATE_REMINDER"
    due = (await db.get(Reminder, uuid.UUID(row["id"])))
    due.fire_at = utc_now() - timedelta(seconds=1)
    await db.commit()

    async def worker():
        async with AsyncSessionLocal() as s:
            return await dispatch(await tenant_session(s))

    assert sum(await asyncio.gather(worker(), worker())) == 1 and await worker() == 0
    assert await count(db, Notification, Notification.topic == f"reminder:{row['id']}") == 1
    seen = await people.seller.data(f"/reminders/{row['id']}")
    assert seen["state"] == "SENT" and seen["sent_at"]
    r = await people.seller.patch(f"/reminders/{row['id']}", {"fire_at": clock("09:50"), "row_version": seen["row_version"]})
    assert r.status_code == 409


async def test_reminder_recipient_and_cancel(people):
    task = await new_task(people, "Who")
    r = await people.seller.post("/reminders", {"task_id": task["id"], "fire_at": clock("09:45"), "recipient_id": people.seller_sr.user_id})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "recipient_id"
    assert (await people.seller.post("/reminders", {"task_id": task["id"], "fire_at": at(minutes=-5), "recipient_id": people.seller.user_id})).status_code == 422
    row = await remind(people, task, clock("09:45"), recipient_id=people.manager.user_id)
    r = await people.seller.patch(f"/reminders/{row['id']}", {"state": "CANCELLED", "row_version": row["row_version"]})
    assert r.status_code == 200 and r.json()["data"]["state"] == "CANCELLED"
    await remind(people, task, clock("09:45"), recipient_id=people.manager.user_id)  # the slot is free again


async def test_ac_060_internal_notes_never_leave(people, db):
    _, contact = await customer(people, "Private")
    for body, visibility in (("Hidden margin", "INTERNAL"), ("Welcome aboard", "EXTERNAL")):
        await people.seller.make("/notes", contact_id=contact["id"], body=body, visibility=visibility)
    assert [n.body for n in await external_notes(db, [uuid.UUID(contact["id"])])] == ["Welcome aboard"]
    assert (await people.seller.post("/notes", {"contact_id": contact["id"], "body": "x", "visibility": "secret"})).status_code == 422
    assert "Hidden margin" not in (await people.manager.get("/contacts/export")).text


async def test_scope_and_merged_contacts(people):
    account, keep = await customer(people, "Timeline")
    retired = await new_contact(people, account, "Old Record")
    note = await people.seller.make("/notes", contact_id=retired["id"], body="Before the merge", visibility="INTERNAL")
    assert (await merge(people, account, keep, retired)).status_code == 200
    assert [n["id"] for n in await people.seller.data(f"/notes?filter=contact_id:{keep['id']}")] == [note["id"]]
    call = await people.seller.make("/calls", contact_id=retired["id"], duration_seconds=5, outcome="BUSY")
    assert call["contact_id"] == keep["id"]  # new activity goes to the survivor
    assert (await people.steward.data(f"/contacts/{keep['id']}"))["activity_count"] == 2
    task = await new_task(people, "Mine")
    for path in (f"/notes/{note['id']}", f"/calls/{call['id']}", f"/tasks/{task['id']}"):
        assert (await people.manager.get(path)).status_code == 200
        assert (await people.seller_sr.get(path)).status_code == 404
    r = await people.seller_sr.post("/notes", {"contact_id": keep["id"], "body": "x", "visibility": "INTERNAL"})
    assert r.status_code == 422
