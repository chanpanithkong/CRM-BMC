"""M05 Activities: tasks, calls, meetings, reminders and notes."""
import uuid
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1._sales import assignees, by_contact, choices, own_documents, require_assignee, require_contact, through_merge
from app.api.v1.leads import Notes, _flush
from app.core import rbac
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error
from app.models.access import Membership, User
from app.models.accounts import Call, Contact
from app.models.base import utc_now
from app.models.sales import Meeting, Note, Reminder, Task
from app.services import audit, reminders as reminder_service
from app.services.crud import Body, Resource, Text255, UtcDatetime, Versioned, build_router, commit, expect_version, ok, plain
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names
from app.services.numbering import local_today, next_number

scope_tasks = own_documents(Task)
STAFF = (rbac.SELLER, rbac.MANAGER)


def _visible_tasks(user):
    return scope_tasks(select(Task.id), user)


async def _contact_names(db, user, rows):
    people = await names(db, Contact.id, Contact.full_name, {r.contact_id for r in rows})
    return [{"contact_name": people.get(r.contact_id)} for r in rows]


async def _check_contact(db, user, values):
    values["contact_id"] = (await require_contact(db, user, values["contact_id"])).id


# ------------------------------------------------------------------ tasks (API-ACT-001 to 007)
class TaskCreate(Body):
    owner_id: uuid.UUID
    contact_id: uuid.UUID
    subject: Text255
    due: UtcDatetime
    notes: Optional[Notes] = None


class TaskUpdate(Versioned):
    """The due time changes only through /reschedule, which moves the reminders with it."""

    owner_id: Optional[uuid.UUID] = None
    contact_id: Optional[uuid.UUID] = None
    subject: Optional[Text255] = None
    notes: Optional[Notes] = None


async def _new_task(db, user, values):
    await _check_contact(db, user, values)
    await require_assignee(db, assignees(user, STAFF), values["owner_id"])
    values.update(branch_id=user.branch_id, doc_no=await next_number(db, "TSK", user.branch), doc_date=local_today(), status="OPEN")


async def _edit_task(db, user, row, changes):
    if row.status != "OPEN":
        raise conflict("INVALID_STATE", "This task is completed and can no longer be edited")
    if changes.get("contact_id", row.contact_id) != row.contact_id:
        await _check_contact(db, user, changes)
    if changes.get("owner_id", row.owner_id) != row.owner_id:
        await require_assignee(db, assignees(user, STAFF), changes["owner_id"])


async def _task_names(db, user, rows):
    owners, now = await user_names(db, {r.owner_id for r in rows}), utc_now()
    people = await _contact_names(db, user, rows)
    return [{**p, "owner_name": owners.get(r.owner_id), "overdue": r.status == "OPEN" and r.due < now} for r, p in zip(rows, people)]


async def _task_detail(db, user, row, data):
    stmt = select(Reminder).where(Reminder.task_id == row.id).order_by(Reminder.fire_at)
    data["reminders"] = await reminders.read(db, user, (await db.execute(stmt)).scalars().all())


def _overdue(raw: str):
    late = and_(Task.status == "OPEN", Task.due < utc_now())
    if raw not in ("true", "false"):
        raise field_error("filter", f"'{raw}' is not a valid value for overdue")
    return late if raw == "true" else ~late


tasks = Resource(
    path="tasks", model=Task, module="act", label="Task", api="API-ACT-001–007",
    fields=("doc_no", "doc_date", "status", "owner_id", "contact_id", "branch_id", "subject", "due", "notes", "completed_at"),
    search=(Task.doc_no, Task.subject),
    filters={"status": Task.status, "owner_id": Task.owner_id, "contact_id": through_merge(Task.contact_id), "overdue": _overdue},
    sorts=("due", "doc_no", "subject", "status"), default_sort="due", create=TaskCreate, update=TaskUpdate, scope=scope_tasks,
    before_create=_new_task, before_update=_edit_task, enrich=_task_names, detail=_task_detail,
)
tasks_router = APIRouter(prefix="/tasks", tags=["Task"], route_class=IdempotentRoute)
can_act = require_permission("act", "update")


@tasks_router.get("/owners")
async def task_owners(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the owner field."""
    return await choices(db, assignees(user, STAFF), q)


async def _open_task(db, user, id_, row_version) -> Task:
    task = await tasks.fetch(db, user, id_, lock=True)
    if task.status != "OPEN":
        raise conflict("INVALID_STATE", "This task is already completed")
    expect_version(task, row_version, None)
    return task


class CompleteRequest(Versioned):
    pass


@tasks_router.post("/{id}/complete")
async def complete(id: uuid.UUID, payload: CompleteRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-ACT-005, BR-ACT-01."""
    task = await _open_task(db, user, id, payload.row_version)
    task.status, task.completed_at, task.completed_by = "COMPLETED", utc_now(), user.id
    cancelled = await reminder_service.cancel(db, task.id)
    await _flush(db)
    await audit.record(db, user, "complete", "tasks", task.id, {"status": "OPEN"}, {"status": "COMPLETED", "reminders_cancelled": cancelled})
    await commit(db)
    return ok(await tasks.read_one(db, user, task))


class RescheduleRequest(Versioned):
    due: UtcDatetime


@tasks_router.post("/{id}/reschedule")
async def reschedule(id: uuid.UUID, payload: RescheduleRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-ACT-006, BR-ACT-02."""
    task = await _open_task(db, user, id, payload.row_version)
    before = task.due
    task.due = payload.due
    await _flush(db)
    moved = await reminder_service.shift(db, task.id, payload.due - before)
    await audit.record(db, user, "reschedule", "tasks", task.id, {"due": plain(before)}, {"due": plain(payload.due), "reminders_moved": moved})
    await commit(db)
    return ok(await tasks.read_one(db, user, task))


# ------------------------------------------------------------------ calls (API-ACT-008 to 010)
class CallCreate(Body):
    contact_id: uuid.UUID
    duration_seconds: Annotated[int, Field(ge=0, le=86_400)]
    outcome: Literal["ANSWERED", "NO_ANSWER", "BUSY", "LEFT_MESSAGE", "WRONG_NUMBER"]


async def _new_call(db, user, values):
    await _check_contact(db, user, values)
    values["branch_id"] = user.branch_id


async def _call_names(db, user, rows):
    callers = await user_names(db, {r.created_by for r in rows})
    return [{**p, "caller_name": callers.get(r.created_by)} for r, p in zip(rows, await _contact_names(db, user, rows))]


calls = Resource(
    path="calls", model=Call, module="act", label="Call", api="API-ACT-008–010", versioned=False, fields=("contact_id", "duration_seconds", "outcome"),
    filters={"contact_id": through_merge(Call.contact_id), "outcome": Call.outcome}, sorts=("duration_seconds",), create=CallCreate,
    scope=by_contact(Call), before_create=_new_call, enrich=_call_names,
)


# ------------------------------------------------------------------ meetings (API-ACT-011 to 015)
class MeetingCreate(Body):
    contact_id: uuid.UUID
    starts: UtcDatetime
    ends: UtcDatetime


class MeetingUpdate(Versioned):
    starts: Optional[UtcDatetime] = None
    ends: Optional[UtcDatetime] = None


def _interval(starts, ends):
    if ends <= starts:  # VR-03
        raise field_error("ends", "The meeting must end after it starts", "INVALID_INTERVAL")


async def _new_meeting(db, user, values):
    _interval(values["starts"], values["ends"])
    await _check_contact(db, user, values)


async def _edit_meeting(db, user, row, changes):
    _interval(changes.get("starts", row.starts), changes.get("ends", row.ends))


meetings = Resource(
    path="meetings", model=Meeting, module="act", label="Meeting", api="API-ACT-011–015", fields=("contact_id", "starts", "ends"),
    filters={"contact_id": through_merge(Meeting.contact_id)}, sorts=("starts", "ends"), default_sort="-starts", create=MeetingCreate,
    update=MeetingUpdate, scope=by_contact(Meeting), before_create=_new_meeting, before_update=_edit_meeting, enrich=_contact_names,
)


# ------------------------------------------------------------------ reminders (API-ACT-016 to 020)
class ReminderCreate(Body):
    task_id: uuid.UUID
    fire_at: UtcDatetime
    recipient_id: uuid.UUID


class ReminderUpdate(Versioned):
    fire_at: Optional[UtcDatetime] = None
    recipient_id: Optional[uuid.UUID] = None
    state: Optional[Literal["CANCELLED"]] = None


def _in_future(values):
    if "fire_at" in values and values["fire_at"] <= utc_now():
        raise field_error("fire_at", "Choose a time in the future")


async def _check_recipient(db, task: Task, recipient_id):
    """Only people who can open the task: its owner, or a manager of its branch."""
    managers = select(Membership.user_id).where(Membership.branch_id == task.branch_id, Membership.role == rbac.MANAGER, Membership.active)
    stmt = select(User.id).where(User.id == recipient_id, User.active, or_(User.id == task.owner_id, User.id.in_(managers)))
    if (await db.execute(stmt)).scalar_one_or_none() is None:
        raise field_error("recipient_id", "Choose the task owner or a manager of the branch", "INVALID_REFERENCE")


async def _reminder_task(db, user, task_id) -> Task:
    # Locked, so a task being completed right now cannot gain a reminder.
    task = (await db.execute(scope_tasks(select(Task).where(Task.id == task_id), user).with_for_update())).scalar_one_or_none()
    if task is None:
        raise field_error("task_id", "Task not found in your scope", "INVALID_REFERENCE")
    if task.status != "OPEN":
        raise conflict("INVALID_STATE", "This task is already completed")
    return task


async def _new_reminder(db, user, values):
    _in_future(values)
    await _check_recipient(db, await _reminder_task(db, user, values["task_id"]), values["recipient_id"])


async def _edit_reminder(db, user, row, changes):
    if row.state != "PENDING":
        raise conflict("INVALID_STATE", "Only a pending reminder can be changed")
    _in_future(changes)
    if "recipient_id" in changes:
        await _check_recipient(db, await _reminder_task(db, user, row.task_id), changes["recipient_id"])


async def _reminder_names(db, user, rows):
    subjects = await names(db, Task.id, Task.subject, {r.task_id for r in rows})
    people = await user_names(db, {r.recipient_id for r in rows})
    return [{"task_subject": subjects.get(r.task_id), "recipient_name": people.get(r.recipient_id)} for r in rows]


reminders = Resource(
    path="reminders", model=Reminder, module="act", label="Reminder", api="API-ACT-016–020",
    fields=("task_id", "fire_at", "recipient_id", "state", "sent_at"),
    filters={"task_id": Reminder.task_id, "state": Reminder.state, "recipient_id": Reminder.recipient_id}, sorts=("fire_at",), default_sort="fire_at",
    create=ReminderCreate, update=ReminderUpdate, scope=lambda stmt, user: stmt.where(Reminder.task_id.in_(_visible_tasks(user))),
    before_create=_new_reminder, before_update=_edit_reminder, enrich=_reminder_names,
    duplicate=("DUPLICATE_REMINDER", "This person already has a reminder for this task at this time"),
)


# ------------------------------------------------------------------ notes (API-ACT-021 to 025)
Visibility = Literal["INTERNAL", "EXTERNAL"]


class NoteCreate(Body):
    contact_id: uuid.UUID
    body: Text255
    visibility: Visibility


class NoteUpdate(Versioned):
    body: Optional[Text255] = None
    visibility: Optional[Visibility] = None


notes = Resource(
    path="notes", model=Note, module="act", label="Note", api="API-ACT-021–025", fields=("contact_id", "body", "visibility"),
    search=(Note.body,), filters={"contact_id": through_merge(Note.contact_id), "visibility": Note.visibility}, create=NoteCreate, update=NoteUpdate,
    scope=by_contact(Note), before_create=_check_contact, enrich=_contact_names,
)

routers = [build_router(tasks, tasks_router), build_router(calls), build_router(meetings), build_router(reminders), build_router(notes)]
