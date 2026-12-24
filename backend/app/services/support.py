"""Case routing, response deadlines and messages to the requester (BR-SUP-01, BR-SUP-02)."""
import base64
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Select, select, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.tenancy import current_tenant
from app.models.access import Branch, Membership, Tenant, User
from app.models.accounts import Channel, Contact
from app.models.base import utc_now
from app.models.platform import Notification
from app.models.support import Case, CaseMessage, Escalation, Queue, Reply, Target
from app.services import consent, messaging
from app.services.contacts import resolve
from app.services.numbering import local_today, next_number

MAX_LEVEL = 3
STALE = timedelta(hours=24)
ERASED = "Erased"
BULK = {"synchronize_session": False}


# ------------------------------------------------------------------ reply text, readable only with the key of its case
def new_text_key() -> str:
    return base64.b64encode(secrets.token_bytes(32)).decode()


def seal(key: str, text: str) -> str:
    nonce = secrets.token_bytes(12)
    return base64.b64encode(nonce + AESGCM(base64.b64decode(key)).encrypt(nonce, text.encode(), None)).decode()


def unseal(key: Optional[str], value: str) -> str:
    if key is None:
        return ERASED
    raw = base64.b64decode(value)
    return AESGCM(base64.b64decode(key)).decrypt(raw[:12], raw[12:], None).decode()


# ------------------------------------------------------------------ routing
def agents(branch_id: uuid.UUID) -> Select[Any]:
    """Support agents who can take work in this branch now."""
    active = select(Membership.user_id).join(Branch, Branch.id == Membership.branch_id).where(
        Membership.role == rbac.AGENT, Membership.active, Branch.active, Branch.id == branch_id)
    return select(User).where(User.active, User.support_grant_id.is_(None), User.id.in_(active))


async def available_owner(db: AsyncSession, queue: Queue) -> Optional[uuid.UUID]:
    """FR-102: the queue owner, or nobody when the owner cannot take work."""
    return (await db.execute(agents(queue.branch_id).with_only_columns(User.id).where(User.id == queue.owner_id))).scalar_one_or_none()


async def tell_assignee(db: AsyncSession, case: Case) -> None:
    if case.assignee_id:
        db.add(Notification(user_id=case.assignee_id, title="New case for you", message=case.doc_no, href=f"/cases?open={case.id}", topic=f"case:{case.id}"))
    else:
        await tell_managers(db, case.branch_id, "Case without an owner", case.doc_no, f"/cases?open={case.id}", f"case:{case.id}")


async def tell_managers(db: AsyncSession, branch_id: uuid.UUID, title: str, message: str, href: str, topic: str, severity: str = "WARNING") -> None:
    members = select(Membership.user_id).where(Membership.role == rbac.MANAGER, Membership.active, Membership.branch_id == branch_id)
    ids = set((await db.execute(select(User.id).where(User.active, User.id.in_(members)))).scalars())
    ids -= set((await db.execute(select(Notification.user_id).where(Notification.topic == topic, ~Notification.is_read))).scalars())
    db.add_all(Notification(user_id=i, title=title, message=message, href=href, topic=topic, severity=severity) for i in ids)


async def set_deadline(db: AsyncSession, case: Case) -> None:
    """Elapsed time from the moment the case was opened. Without a target for the priority there is no deadline."""
    if case.first_reply:
        return
    stmt = select(Target.minutes).where(Target.queue_id == case.queue_id, Target.priority == case.priority)
    case.target_minutes = (await db.execute(stmt)).scalar_one_or_none()
    case.due_at = case.created_at + timedelta(minutes=case.target_minutes) if case.target_minutes else None


async def open_case(db: AsyncSession, queue: Queue, contact_id: uuid.UUID, priority: str, subject: str, notes: Optional[str] = None, announce: bool = True) -> Case:
    """Caller audits and commits."""
    branch = (await db.execute(select(Branch).where(Branch.id == queue.branch_id))).scalar_one()
    case = Case(
        branch_id=branch.id, doc_no=await next_number(db, "CAS", branch), doc_date=local_today(), status="OPEN", contact_id=contact_id, queue_id=queue.id,
        assignee_id=await available_owner(db, queue), priority=priority, subject=subject, notes=notes, created_at=utc_now(), text_key=new_text_key(),
    )
    await set_deadline(db, case)
    db.add(case)
    await db.flush()
    await tell_assignee(db, case)
    if announce:
        queue_message(db, case, "OPENED", f"opened:{case.id}")
    return case


# ------------------------------------------------------------------ escalation
async def escalate(db: AsyncSession, case_id: uuid.UUID, now: Optional[datetime] = None) -> int:
    """BR-SUP-01, FR-108: one record per level passed without a public reply. Private notes do not stop the clock. Caller commits."""
    now = now or utc_now()
    case = (await db.execute(select(Case).where(Case.id == case_id).with_for_update().execution_options(populate_existing=True))).scalar_one()
    if case.status != "OPEN" or case.first_reply or not case.due_at or case.due_at > now:
        return 0
    step = timedelta(minutes=case.target_minutes)  # type: ignore[arg-type]
    reached = min(int((now - case.created_at) / step), MAX_LEVEL)
    insert = (postgresql if db.get_bind().dialect.name == "postgresql" else sqlite).insert(Escalation)
    new = []
    for level in range(1, reached + 1):
        stmt = insert.values(
            id=uuid.uuid4(), tenant_id=current_tenant(db), branch_id=case.branch_id, case_id=case.id, level=level,
            due_at=case.created_at + step * level, created_at=utc_now(),
        ).on_conflict_do_nothing(index_elements=["case_id", "level"])
        if (await db.execute(stmt.returning(Escalation.id))).scalar_one_or_none():
            new.append(level)
    if new:
        href, topic = f"/cases?open={case.id}", f"escalation:{case.id}:{new[-1]}"
        if case.assignee_id:
            db.add(Notification(user_id=case.assignee_id, title="Case needs an answer now", message=case.doc_no, href=href, topic=topic, severity="WARNING"))
        await tell_managers(db, case.branch_id, "Case escalated: no answer in time", case.doc_no, href, topic)
    return len(new)


async def _release_unavailable(db: AsyncSession) -> None:
    """Open cases of people who can no longer take work become unassigned, where everyone in support can see them."""
    working = select(Membership.user_id).join(User, User.id == Membership.user_id).where(
        Membership.role == rbac.AGENT, Membership.active, User.active, Membership.branch_id == Case.branch_id).correlate(Case)
    stmt = select(Case).where(Case.status == "OPEN", Case.assignee_id.is_not(None), Case.assignee_id.not_in(working)).with_for_update(skip_locked=True)
    for case in (await db.execute(stmt)).scalars().all():
        case.assignee_id = None
        await tell_assignee(db, case)
    await db.commit()


async def work(db: AsyncSession) -> int:
    await _release_unavailable(db)
    top = select(Escalation.id).where(Escalation.case_id == Case.id, Escalation.level == MAX_LEVEL).correlate(Case).exists()
    due = select(Case.id).where(Case.status == "OPEN", Case.first_reply.is_(None), Case.due_at <= utc_now(), ~top).order_by(Case.due_at).limit(500)
    made = 0
    for case_id in (await db.execute(due)).scalars().all():
        made += await escalate(db, case_id)
        await db.commit()
    await send_messages(db)
    return made


# ------------------------------------------------------------------ messages to the requester
def queue_message(db: AsyncSession, case: Case, kind: str, event_key: str, reply_id: Optional[uuid.UUID] = None) -> None:
    """The unique event_key makes a repeated action send nothing new (FR-098)."""
    db.add(CaseMessage(case_id=case.id, kind=kind, event_key=event_key, reply_id=reply_id))


RESOLUTIONS = {
    "SOLVED": ("Solved", "បានដោះស្រាយ"), "WORKAROUND": ("Solved another way", "ដោះស្រាយតាមវិធីផ្សេង"), "DUPLICATE": ("Handled in another case", "ដោះស្រាយក្នុងករណីផ្សេង"),
    "NO_FAULT": ("No fault found", "រកមិនឃើញបញ្ហា"), "WITHDRAWN": ("Withdrawn by the customer", "អតិថិជនបានដកសំណើ"),
}
TEXT = {
    "OPENED": {
        "en": "We received your request {no}: {subject}.{target} Reply to this message to add details.",
        "km": "យើងបានទទួលសំណើរបស់អ្នក {no}៖ {subject}។{target} សូមឆ្លើយតបសារនេះដើម្បីបន្ថែមព័ត៌មាន។",
    },
    "RESOLVED": {"en": "Your request {no} is resolved: {result}. Reply to this message if you still need help.", "km": "សំណើរបស់អ្នក {no} ត្រូវបានដោះស្រាយ៖ {result}។ សូមឆ្លើយតបសារនេះ ប្រសិនបើអ្នកនៅតែត្រូវការជំនួយ។"},
    "REPLY": {"en": "{text}", "km": "{text}"},
}
TARGET = {"en": " We aim to answer within {n} minutes.", "km": " យើងនឹងព្យាយាមឆ្លើយតបក្នុងរយៈពេល {n} នាទី។"}


async def _reach(db: AsyncSession, contact_id: uuid.UUID) -> tuple[Contact, Optional[Channel]]:
    """The requester's own address: verified, email first, and not refused for service messages."""
    contact = await resolve(db, (await db.execute(select(Contact).where(Contact.id == contact_id).execution_options(populate_existing=True))).scalar_one())
    stmt = consent.sendable("SERVICE").where(Channel.contact_id == contact.id).order_by((Channel.medium != "email"), Channel.created_at).limit(1)
    return contact, (await db.execute(stmt.execution_options(populate_existing=True))).scalars().first()


async def _prepare(db: AsyncSession, row: CaseMessage) -> Any:
    if row.created_at < utc_now() - STALE:
        return "TOO_LATE"
    case = (await db.execute(select(Case).where(Case.id == row.case_id).execution_options(populate_existing=True))).scalar_one()
    contact, channel = await _reach(db, case.contact_id)
    if channel is None:
        return "NO_ADDRESS"
    lang = "km" if contact.preferred_language == "km" else "en"
    text = ""
    if row.reply_id:
        reply = (await db.execute(select(Reply).where(Reply.id == row.reply_id))).scalar_one()
        if reply.visibility != "PUBLIC":  # FR-106
            return "PRIVATE"
        text = unseal(case.text_key, reply.message)
    if row.kind == "RESOLVED" and case.resolution_code is None:
        return "REOPENED"
    values = {
        "no": case.doc_no, "subject": case.subject, "text": text, "target": TARGET[lang].format(n=case.target_minutes) if case.target_minutes else "",
        "result": RESOLUTIONS[case.resolution_code][lang == "km"] if case.resolution_code else "",
    }
    sender = (await db.execute(select(Tenant.display_name).where(Tenant.id == case.tenant_id))).scalar_one()
    return messaging.Message(channel.medium, channel.address, messaging.one_line(f"[{case.doc_no}] {case.subject}"), f"{TEXT[row.kind][lang].format(**values)}\n\n{sender}")


async def send_messages(db: AsyncSession, limit: int = 500) -> int:
    if messaging.transport() is None:
        return 0
    await messaging.give_up_uncertain(db, CaseMessage)
    waiting = select(CaseMessage.id).where(CaseMessage.delivery_state == "PENDING").order_by(CaseMessage.created_at).limit(limit)
    sent = 0
    for message_id in (await db.execute(waiting)).scalars().all():
        try:
            result = await messaging.deliver(db, CaseMessage, message_id, lambda row: _prepare(db, row))
        except messaging.Unavailable:
            break
        if result:
            sent += 1
            if result.delivered:
                done = update(CaseMessage).where(CaseMessage.id == message_id).values(delivery_state="DELIVERED", row_version=CaseMessage.row_version + 1)
                await db.execute(done, execution_options=BULK)
                await db.commit()
    return sent


async def public_replies(db: AsyncSession, case: Case) -> list[Reply]:
    """The only way replies may enter anything for the customer (FR-106)."""
    stmt = select(Reply).where(Reply.case_id == case.id, Reply.visibility == "PUBLIC").order_by(Reply.created_at)
    return list((await db.execute(stmt)).scalars())
