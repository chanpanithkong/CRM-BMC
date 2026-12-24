"""M09 Support: cases, queues, targets, replies and escalations."""
import uuid
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import Field, StringConstraints
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1._sales import choices, require_contact, through_merge
from app.api.v1.leads import Notes, _flush
from app.core import rbac
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error, forbidden
from app.models.accounts import Contact
from app.models.access import User
from app.models.base import utc_now
from app.models.renewals import Handoff
from app.models.support import Case, CaseMessage, Escalation, Queue, Reply, Target
from app.services import audit, messaging, support as service
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, dump, expect_version, linked, ok
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names

Priority = Literal["LOW", "NORMAL", "HIGH", "URGENT"]
can_view, can_act, can_create = (require_permission("sup", a) for a in ("view", "update", "create"))


# ------------------------------------------------------------------ record scope (section 16.3): agents work their queues, managers their branch
def scope_queues(stmt, user):
    return stmt.where(Queue.branch_id == user.branch_id)


def scope_cases(stmt, user):
    stmt = stmt.where(Case.branch_id == user.branch_id)
    if user.role != rbac.AGENT:
        return stmt
    return stmt.where(or_(Case.assignee_id == user.id, Case.assignee_id.is_(None)))  # an unassigned case stays visible to all (FR-102)


def visible_cases(user):
    return scope_cases(select(Case.id), user)


# ------------------------------------------------------------------ queues (API-SUP-010 to 014)
class QueueCreate(Body):
    label: Text255
    owner_id: uuid.UUID


class QueueUpdate(Versioned):
    label: Optional[Text255] = None
    owner_id: Optional[uuid.UUID] = None


async def _agent(db, user, owner_id):
    if (await db.execute(service.agents(user.branch_id).where(User.id == owner_id))).scalar_one_or_none() is None:
        raise field_error("owner_id", "Choose an active support agent of this branch", "INELIGIBLE_OWNER")


async def _new_queue(db, user, values):
    await _agent(db, user, values["owner_id"])
    values["branch_id"] = user.branch_id


async def _edit_queue(db, user, row, changes):
    if changes.get("owner_id", row.owner_id) != row.owner_id:
        await _agent(db, user, changes["owner_id"])


async def _queue_changed(db, user, row, changes):
    """Open work follows the queue to its new owner, unanswered or not."""
    if "owner_id" not in changes:
        return
    stmt = select(Case).where(Case.queue_id == row.id, Case.status == "OPEN", or_(Case.assignee_id.is_(None), Case.assignee_id != row.owner_id)).with_for_update()
    for case in (await db.execute(stmt)).scalars().all():
        case.assignee_id = row.owner_id
        await service.tell_assignee(db, case)
    await _flush(db)


async def _queue_names(db, user, rows):
    owners = await user_names(db, {r.owner_id for r in rows})
    able = set((await db.execute(service.agents(user.branch_id).with_only_columns(User.id))).scalars())
    return [{"owner_name": owners.get(r.owner_id), "owner_available": r.owner_id in able} for r in rows]


queues = Resource(
    path="queues", model=Queue, module="sup", label="Queue", api="API-SUP-010–014", fields=("label", "owner_id", "branch_id"), search=(Queue.label,),
    filters={"owner_id": Queue.owner_id}, sorts=("label",), default_sort="label", create=QueueCreate, update=QueueUpdate, scope=scope_queues,
    before_create=_new_queue, before_update=_edit_queue, after_update=_queue_changed, enrich=_queue_names,
    duplicate=("DUPLICATE_QUEUE", "A queue with this name already exists in this branch"),
)
queues_router = APIRouter(prefix="/queues", tags=["Queue"], route_class=IdempotentRoute)


@queues_router.get("/owners")
async def queue_owners(q: str = "", user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Choices for the owner field."""
    return await choices(db, service.agents(user.branch_id), q)


async def _queue(db: AsyncSession, user: CurrentUser, queue_id: uuid.UUID) -> Queue:
    queue = (await db.execute(scope_queues(select(Queue).where(Queue.id == queue_id), user))).scalar_one_or_none()
    if queue is None:
        raise field_error("queue_id", "Queue not found in your scope", "INVALID_REFERENCE")
    return queue


# ------------------------------------------------------------------ targets (API-SUP-015 to 019)
Minutes = Annotated[int, Field(gt=0, le=525_600)]  # FR-104


class TargetCreate(Body):
    queue_id: uuid.UUID
    priority: Priority
    minutes: Minutes


class TargetUpdate(Versioned):
    minutes: Optional[Minutes] = None


async def _new_target(db, user, values):
    await _queue(db, user, values["queue_id"])


async def _target_names(db, user, rows):
    labels = await names(db, Queue.id, Queue.label, {r.queue_id for r in rows})
    return [{"queue_label": labels.get(r.queue_id)} for r in rows]


targets = Resource(
    path="targets", model=Target, module="sup", label="Target", api="API-SUP-015–019", fields=("queue_id", "priority", "minutes"),
    filters={"queue_id": Target.queue_id, "priority": Target.priority}, sorts=("minutes", "priority"), default_sort="minutes", create=TargetCreate, update=TargetUpdate,
    scope=lambda stmt, user: stmt.where(Target.queue_id.in_(scope_queues(select(Queue.id), user))), before_create=_new_target, enrich=_target_names,
    duplicate=("DUPLICATE_TARGET", "This queue already has a target for this priority"),
)


# ------------------------------------------------------------------ cases (API-SUP-001 to 009)
class CaseCreate(Body):
    """The first reply is recorded by the server when it happens."""

    contact_id: uuid.UUID
    queue_id: uuid.UUID
    priority: Priority
    subject: Text255
    notes: Optional[Notes] = None


class CaseUpdate(Versioned):
    queue_id: Optional[uuid.UUID] = None
    priority: Optional[Priority] = None
    subject: Optional[Text255] = None
    notes: Optional[Notes] = None


async def _edit_case(db, user, row, changes):
    if row.status != "OPEN":
        raise conflict("INVALID_STATE", "Reopen the case before changing it")
    moved = changes.get("queue_id", row.queue_id) != row.queue_id
    if moved:
        queue = await _queue(db, user, changes["queue_id"])
        row.queue_id, row.assignee_id = queue.id, await service.available_owner(db, queue)
        await service.tell_assignee(db, row)
    if moved or changes.get("priority", row.priority) != row.priority:
        row.priority = changes.get("priority", row.priority)
        await service.set_deadline(db, row)


def late():
    """Open, still without a public reply, and past its deadline."""
    return and_(Case.status == "OPEN", Case.first_reply.is_(None), Case.due_at.is_not(None), Case.due_at < utc_now())


def _yes_no(name, condition):
    def parse(raw: str):
        if raw not in ("true", "false"):
            raise field_error("filter", f"'{raw}' is not a valid value for {name}")
        return condition() if raw == "true" else ~condition()

    return parse


async def _case_names(db, user, rows):
    people = await names(db, Contact.id, Contact.full_name, {r.contact_id for r in rows})
    labels, agents = await names(db, Queue.id, Queue.label, {r.queue_id for r in rows}), await user_names(db, {r.assignee_id for r in rows})
    now = utc_now()
    return [
        {
            "contact_name": people.get(r.contact_id), "queue_label": labels.get(r.queue_id), "assignee_name": agents.get(r.assignee_id),
            "overdue": r.status == "OPEN" and r.first_reply is None and r.due_at is not None and r.due_at < now,
        }
        for r in rows
    ]


async def _case_detail(db, user, row, data):
    thread = (await db.execute(select(Reply).where(Reply.case_id == row.id).order_by(Reply.created_at))).scalars().all()
    raised = (await db.execute(select(Escalation).where(Escalation.case_id == row.id).order_by(Escalation.level))).scalars().all()
    sent = (await db.execute(select(CaseMessage).where(CaseMessage.case_id == row.id).order_by(CaseMessage.created_at))).scalars().all()
    handoff = (await db.execute(select(Handoff).where(Handoff.case_id == row.id))).scalar_one_or_none()
    data.update(
        replies=await replies.read(db, user, thread), escalations=[dump(e, "id", "level", "due_at") for e in raised],
        messages=[dump(m, "id", "kind", "reply_id", "delivery_state", "sent_at", "last_error") for m in sent], message_service=messaging.mode(),
        handoff={**dump(handoff, "id", "acknowledged", "acknowledged_at"), "mine": handoff.agent_id == user.id} if handoff else None,
    )


cases = Resource(
    path="cases", model=Case, module="sup", label="Case", api="API-SUP-001–009",
    fields=(
        "doc_no", "doc_date", "status", "contact_id", "queue_id", "assignee_id", "branch_id", "priority", "subject", "target_minutes", "due_at", "first_reply",
        "response_minutes", "resolution_code", "completed_at", "notes",
    ),
    search=(Case.doc_no, Case.subject, linked(Case.contact_id, select(Contact.id), Contact.full_name)),
    filters={
        "status": Case.status, "priority": Case.priority, "queue_id": Case.queue_id, "contact_id": through_merge(Case.contact_id),
        "overdue": _yes_no("overdue", late), "unassigned": _yes_no("unassigned", lambda: Case.assignee_id.is_(None)),
    },
    sorts=("doc_no", "doc_date", "due_at", "priority", "status", "subject"), update=CaseUpdate, scope=scope_cases, before_update=_edit_case,
    enrich=_case_names, detail=_case_detail,
)
cases_router = APIRouter(prefix="/cases", tags=["Case"], route_class=IdempotentRoute)


@cases_router.post("", status_code=201)
async def create_case(payload: CaseCreate, user: CurrentUser = Depends(can_create), db: AsyncSession = Depends(get_db)):
    """API-SUP-002: route to the queue owner, set the deadline and tell the requester (FR-099, FR-102)."""
    contact = await require_contact(db, user, payload.contact_id)
    queue = await _queue(db, user, payload.queue_id)
    case = await service.open_case(db, queue, contact.id, payload.priority, payload.subject, payload.notes)
    await _flush(db)
    await audit.record(db, user, "create", "cases", case.id, after=dump(case, *cases.fields))
    await commit(db)
    return ok(await cases.read_one(db, user, case))


async def _done(db, user, case):
    await commit(db)
    return ok(await cases.read_one(db, user, case))


class EscalateRequest(Versioned):
    pass


@cases_router.post("/{id}/escalate")
async def escalate(id: uuid.UUID, payload: EscalateRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-SUP-005, BR-SUP-01: the check that also runs by itself. Repeating it adds nothing."""
    case = await cases.fetch(db, user, id, lock=True)
    expect_version(case, payload.row_version, None)
    if case.status != "OPEN" or case.first_reply:
        raise conflict("INVALID_STATE", "This case already has an answer")
    if case.due_at is None:
        raise conflict("INVALID_STATE", "This queue has no response target for this priority")
    if case.due_at > utc_now():
        raise conflict("TOO_EARLY", "The response deadline has not passed yet")
    made = await service.escalate(db, case.id)
    await _flush(db)
    if made:
        await audit.record(db, user, "escalate", "cases", case.id, after={"new_levels": made})
    return await _done(db, user, case)


class ResolveRequest(Versioned):
    resolution_code: Literal["SOLVED", "WORKAROUND", "DUPLICATE", "NO_FAULT", "WITHDRAWN"]


@cases_router.post("/{id}/resolve")
async def resolve(id: uuid.UUID, payload: ResolveRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-SUP-006, BR-SUP-02: a retry returns the resolved case and sends nothing more."""
    case = await cases.fetch(db, user, id, lock=True)
    if case.status == "RESOLVED" and case.resolution_code == payload.resolution_code:
        return ok(await cases.read_one(db, user, case))
    expect_version(case, payload.row_version, None)
    if case.status != "OPEN":
        raise conflict("INVALID_STATE", "Only an open case can be resolved")
    case.status, case.resolution_code, case.times_resolved = "RESOLVED", payload.resolution_code, case.times_resolved + 1
    case.completed_at, case.completed_by = utc_now(), user.id
    service.queue_message(db, case, "RESOLVED", f"resolved:{case.id}:{case.times_resolved}")
    await _flush(db)
    await audit.record(db, user, "resolve", "cases", case.id, {"status": "OPEN"}, {"status": "RESOLVED", "resolution_code": case.resolution_code})
    return await _done(db, user, case)


class CloseRequest(Versioned):
    pass


@cases_router.post("/{id}/close")
async def close(id: uuid.UUID, payload: CloseRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-SUP-007."""
    case = await cases.fetch(db, user, id, lock=True)
    expect_version(case, payload.row_version, None)
    if case.status != "RESOLVED":
        raise conflict("INVALID_STATE", "Resolve the case before closing it")
    case.status = "CLOSED"
    await _flush(db)
    await audit.record(db, user, "close", "cases", case.id, {"status": "RESOLVED"}, {"status": "CLOSED"})
    return await _done(db, user, case)


class ReopenRequest(Versioned):
    reason: Text255


@cases_router.post("/{id}/reopen")
async def reopen(id: uuid.UUID, payload: ReopenRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-SUP-008, FR-100: earlier replies stay. The response clock measures the first answer only and does not restart."""
    case = await cases.fetch(db, user, id, lock=True)
    expect_version(case, payload.row_version, None)
    if case.status != "RESOLVED":
        raise conflict("INVALID_STATE", "Only a resolved case can be reopened")
    queue = (await db.execute(select(Queue).where(Queue.id == case.queue_id))).scalar_one()
    before = {"status": "RESOLVED", "resolution_code": case.resolution_code}
    case.status, case.resolution_code, case.completed_at, case.completed_by = "OPEN", None, None, None
    case.assignee_id = await service.available_owner(db, queue)
    await _flush(db)
    await audit.record(db, user, "reopen", "cases", case.id, before, {"status": "OPEN"}, payload.reason)
    return await _done(db, user, case)


class AcknowledgeRequest(Versioned):
    pass


@cases_router.post("/{id}/acknowledge")
async def acknowledge(id: uuid.UUID, payload: AcknowledgeRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """FR-120: the assigned agent takes over the onboarding. Agents have no access to Renewals, so they do it on the onboarding case."""
    case = await cases.fetch(db, user, id, lock=True)
    handoff = (await db.execute(select(Handoff).where(Handoff.case_id == case.id).with_for_update())).scalar_one_or_none()
    if handoff is None:
        raise conflict("INVALID_STATE", "This case is not an onboarding case")
    if handoff.acknowledged:  # a second acknowledgement changes nothing
        return ok(await cases.read_one(db, user, case))
    if user.role != rbac.AGENT or case.assignee_id != user.id:
        raise forbidden("Only the assigned support agent can acknowledge the onboarding", "NOT_ASSIGNED")
    handoff.agent_id, handoff.acknowledged, handoff.acknowledged_at = user.id, True, utc_now()
    await _flush(db)
    await audit.record(db, user, "acknowledge", "handoffs", handoff.id, {"acknowledged": False}, {"acknowledged": True})
    return await _done(db, user, case)


@cases_router.get("/{id}/thread")
async def customer_thread(id: uuid.UUID, user: CurrentUser = Depends(can_view), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """FR-106: the conversation as the customer has it. Private notes are not in it."""
    case = await cases.fetch(db, user, id)
    return ok([{"id": str(r.id), "message": service.unseal(case.text_key, r.message), "created_at": r.created_at.isoformat()} for r in await service.public_replies(db, case)])


# ------------------------------------------------------------------ replies (API-SUP-020 to 022)
class ReplyCreate(Body):
    case_id: uuid.UUID
    author_id: uuid.UUID
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    visibility: Literal["PUBLIC", "PRIVATE"]


async def _reply_text(db, user, rows):
    found = {c.id: c for c in (await db.execute(select(Case).where(Case.id.in_({r.case_id for r in rows})))).scalars()}
    authors = await user_names(db, {r.author_id for r in rows})
    return [{"case_no": found[r.case_id].doc_no, "author_name": authors.get(r.author_id), "message": service.unseal(found[r.case_id].text_key, r.message)} for r in rows]


def in_case(model):
    return lambda stmt, user: stmt.where(model.case_id.in_(visible_cases(user)))


replies = Resource(
    path="replies", model=Reply, module="sup", label="Reply", api="API-SUP-020–022", versioned=False, fields=("case_id", "author_id", "visibility"),
    filters={"case_id": Reply.case_id, "visibility": Reply.visibility, "author_id": Reply.author_id}, sorts=("visibility",), scope=in_case(Reply), enrich=_reply_text,
)
replies_router = APIRouter(prefix="/replies", tags=["Reply"], route_class=IdempotentRoute)


@replies_router.post("", status_code=201)
async def create_reply(payload: ReplyCreate, user: CurrentUser = Depends(can_create), db: AsyncSession = Depends(get_db)):
    """API-SUP-021: a public reply goes to the requester and stops the response clock; a private note does neither."""
    if payload.author_id != user.id:
        raise field_error("author_id", "You can only write in your own name", "INVALID_REFERENCE")
    stmt = scope_cases(select(Case).where(Case.id == payload.case_id), user).with_for_update().execution_options(populate_existing=True)
    case = (await db.execute(stmt)).scalar_one_or_none()
    if case is None:
        raise field_error("case_id", "Case not found in your scope", "INVALID_REFERENCE")
    if case.status == "CLOSED":
        raise conflict("INVALID_STATE", "This case is closed")
    if case.text_key is None:
        raise conflict("INVALID_STATE", "This contact was erased")
    now, public = utc_now(), payload.visibility == "PUBLIC"
    reply = Reply(case_id=case.id, author_id=user.id, message=service.seal(case.text_key, payload.message), visibility=payload.visibility, branch_id=case.branch_id, created_at=now)
    db.add(reply)
    await _flush(db)
    if public:
        if case.first_reply is None:
            case.first_reply, case.response_minutes = now, int((now - case.created_at).total_seconds() // 60)
        if case.assignee_id is None and user.role == rbac.AGENT:
            case.assignee_id = user.id  # whoever answers an unassigned case takes it
        service.queue_message(db, case, "REPLY", f"reply:{reply.id}", reply.id)
    await _flush(db)
    await audit.record(db, user, "reply", "cases", case.id, after={"visibility": payload.visibility, "reply_id": str(reply.id)})
    await commit(db)
    return ok(await replies.read_one(db, user, reply))


# ------------------------------------------------------------------ escalations (API-SUP-023, 024)
async def _case_numbers(db, user, rows):
    numbers = await names(db, Case.id, Case.doc_no, {r.case_id for r in rows})
    return [{"case_no": numbers.get(r.case_id)} for r in rows]


escalations = Resource(
    path="escalations", model=Escalation, module="sup", label="Escalation", api="API-SUP-023–024", versioned=False, fields=("case_id", "due_at", "level"),
    filters={"case_id": Escalation.case_id, "level": Escalation.level}, sorts=("due_at", "level"), default_sort="-due_at", scope=in_case(Escalation), enrich=_case_numbers,
)

routers = [
    build_router(cases, cases_router), build_router(queues, queues_router), build_router(targets), build_router(replies, replies_router), build_router(escalations),
]
