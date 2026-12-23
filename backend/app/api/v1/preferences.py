"""M07 Preferences: preferences, proofs, withdrawals, holds and privacy requests."""
import json
import uuid
from datetime import date, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.accounts import _visible_contacts, scope_channels
from app.api.v1.leads import Notes, _flush
from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.crypto import mask_address
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error, forbidden
from app.models.accounts import Channel, Contact, Hold
from app.models.base import utc_now
from app.models.privacy import Preference, PrivacyRequest, Proof, Withdrawal
from app.services import audit, consent, contacts as contact_service, privacy
from app.services.crud import Body, Resource, Text255, UtcDatetime, Versioned, build_router, commit, dump, expect_version, ok
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names
from app.services.notify import notify_role
from app.services.numbering import local_today, next_number

Purpose = Literal["MARKETING", "SURVEY", "SERVICE"]
can_view, can_act, can_manage = (require_permission("cns", a) for a in ("view", "update", "manage"))
DOWNLOAD_DAYS = 7


# ------------------------------------------------------------------ record scope: the caller's contacts (section 16.3)
def scope_preferences(stmt, user):
    return stmt.where(Preference.channel_id.in_(scope_channels(select(Channel.id), user)))


def in_preference(column):
    return lambda stmt, user: stmt.where(column.in_(scope_preferences(select(Preference.id), user)))


def of_contact(column):
    return lambda stmt, user: stmt.where(column.in_(_visible_contacts(user)))


async def _channel(db: AsyncSession, user: CurrentUser, channel_id: uuid.UUID) -> Channel:
    channel = (await db.execute(scope_channels(select(Channel).where(Channel.id == channel_id), user))).scalar_one_or_none()
    if channel is None:
        raise field_error("channel_id", "Channel not found in your scope", "INVALID_REFERENCE")
    if channel.redacted_at:
        raise conflict("INVALID_STATE", "This address was erased")
    return channel


def _name_of(column):
    """The contact's name, so lists can be searched by it."""
    return select(Contact.full_name).where(Contact.id == column).correlate(column.class_).scalar_subquery()


# ------------------------------------------------------------------ preferences (API-CNS-001 to 007)
class PreferenceCreate(Body):
    channel_id: uuid.UUID
    purpose: Purpose
    decision: Literal["GRANTED", "DENIED"]
    effective: UtcDatetime


class PreferenceUpdate(Versioned):
    """Channel and purpose are fixed: the evidence was given for them (FR-078)."""

    decision: Optional[Literal["GRANTED", "DENIED"]] = None
    effective: Optional[UtcDatetime] = None


async def _new_preference(db, user, values):
    await _channel(db, user, values["channel_id"])


async def _last_withdrawal(db: AsyncSession, preference_id: uuid.UUID) -> Optional[Withdrawal]:
    stmt = select(Withdrawal).where(Withdrawal.preference_id == preference_id).order_by(Withdrawal.received.desc()).limit(1)
    return (await db.execute(stmt)).scalar_one_or_none()


async def _edit_preference(db, user, row, changes):
    if row.erasure == "REDACTED":
        raise conflict("INVALID_STATE", "This address was erased")
    if row.decision == "WITHDRAWN" and "decision" not in changes:
        raise conflict("INVALID_STATE", "Permission was withdrawn. Record a new decision to change it.")
    if changes.get("decision", row.decision) == "GRANTED":
        last = await _last_withdrawal(db, row.id)
        if last and changes.get("effective", row.effective) <= last.received:
            raise field_error("effective", "Permission was withdrawn after this time. A new permission must be later.", "WITHDRAWN_SINCE")


async def _preference_names(db, user, rows):
    channels = {c.id: c for c in (await db.execute(select(Channel).where(Channel.id.in_({r.channel_id for r in rows})))).scalars()}
    people = await names(db, Contact.id, Contact.full_name, {c.contact_id for c in channels.values()})
    open_now = {p: await consent.allowed(db, p, [r.channel_id for r in rows if r.purpose == p]) for p in {r.purpose for r in rows}}
    return [
        {
            "contact_id": str(c.contact_id), "contact_name": people.get(c.contact_id), "medium": c.medium,
            "address": None if c.redacted_at else mask_address(c.address), "may_send": r.channel_id in open_now[r.purpose],
        }
        for r, c in ((r, channels[r.channel_id]) for r in rows)
    ]


async def _preference_detail(db, user, row, data):
    for key, res, model in (("proofs", proofs, Proof), ("withdrawals", withdrawals, Withdrawal)):
        found = (await db.execute(select(model).where(model.preference_id == row.id).order_by(model.created_at.desc()))).scalars().all()
        data[key] = [dump(x, "id", *res.fields) for x in found]


preferences = Resource(
    path="preferences", model=Preference, module="cns", label="Preference", api="API-CNS-001–007",
    fields=("channel_id", "purpose", "decision", "effective", "erasure"),
    search=(select(Contact.full_name).join(Channel, Channel.contact_id == Contact.id).where(Channel.id == Preference.channel_id).correlate(Preference).scalar_subquery(),),
    filters={"channel_id": Preference.channel_id, "purpose": Preference.purpose, "decision": Preference.decision, "erasure": Preference.erasure},
    sorts=("purpose", "decision", "effective"), create=PreferenceCreate, update=PreferenceUpdate, scope=scope_preferences,
    before_create=_new_preference, before_update=_edit_preference, enrich=_preference_names, detail=_preference_detail,
    duplicate=("DUPLICATE_PREFERENCE", "This address already has a decision for this purpose; change that one"),
)
preferences_router = APIRouter(prefix="/preferences", tags=["Preference"], route_class=IdempotentRoute)


class WithdrawRequest(Versioned):
    origin: Text255
    received: Optional[UtcDatetime] = None


@preferences_router.post("/{id}/withdraw")
async def withdraw(id: uuid.UUID, payload: WithdrawRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-CNS-005, BR-CNS-01: from this moment nothing with this purpose is sent, queued messages included."""
    row = await preferences.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.decision == "WITHDRAWN":
        raise conflict("INVALID_STATE", "This permission was already withdrawn")
    received = payload.received or utc_now()
    if received > utc_now():
        raise field_error("received", "This time is in the future")
    before = dump(row, "decision", "effective")
    db.add(Withdrawal(preference_id=row.id, received=received, origin=payload.origin, branch_id=user.branch_id))
    row.decision, row.effective = "WITHDRAWN", received
    await _flush(db)
    await audit.record(db, user, "withdraw", "preferences", row.id, before, dump(row, *before), payload.origin)
    await commit(db)
    return ok(await preferences.read_one(db, user, row))


async def _reviewer(request: PrivacyRequest, user: CurrentUser) -> None:
    """Section 16.5: whoever opened or checked the request cannot also authorize the erasure."""
    if user.id in (request.created_by, request.approved_by):
        raise forbidden("Another data steward must authorize the erasure", "SELF_APPROVAL")


class RedactRequest(Versioned):
    reason: Text255


@preferences_router.post("/{id}/redact")
async def redact(id: uuid.UUID, payload: RedactRequest, user: CurrentUser = Depends(can_manage), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-CNS-006, BR-CNS-02: erase this address under a verified erasure request, or defer it while a hold is active."""
    row = await preferences.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.erasure == "REDACTED":
        raise conflict("INVALID_STATE", "This address was already erased")
    channel = (await db.execute(select(Channel).where(Channel.id == row.channel_id).with_for_update())).scalar_one()
    person = await privacy.whole_person(db, channel.contact_id)
    await db.execute(select(Contact.id).where(Contact.id.in_(person)).order_by(Contact.id).with_for_update())
    stmt = select(PrivacyRequest).where(PrivacyRequest.contact_id.in_(person), PrivacyRequest.request_type == "ERASURE", PrivacyRequest.status == "VERIFIED").limit(1)
    request = (await db.execute(stmt)).scalar_one_or_none()
    if request is None:
        raise conflict("INVALID_STATE", "Erasure needs a verified erasure request for this contact")
    await _reviewer(request, user)
    outcome = await privacy.redact_channel(db, channel)
    if outcome == "DEFERRED":
        await _deferred(db, request)
    await _flush(db)
    await audit.record(db, user, "redact", "preferences", row.id, after={"outcome": outcome, "request": request.doc_no}, reason=payload.reason)
    await commit(db)
    return ok({**(await preferences.read_one(db, user, row)), "outcome": outcome})


async def _deferred(db: AsyncSession, request: PrivacyRequest) -> None:
    request.deferred_at = utc_now()
    await notify_role(db, rbac.STEWARD, "Erasure waits for a legal hold", request.doc_no, f"/privacy-requests?open={request.id}", topic=f"deferred:{request.id}", severity="WARNING")


# ------------------------------------------------------------------ proofs (API-CNS-008 to 010) and withdrawals (011, 012)
class ProofCreate(Body):
    preference_id: uuid.UUID
    evidence_ref: Text255
    captured: UtcDatetime


async def _new_proof(db, user, values):
    stmt = scope_preferences(select(Preference).where(Preference.id == values["preference_id"]), user)
    preference = (await db.execute(stmt)).scalar_one_or_none()
    if preference is None:
        raise field_error("preference_id", "Preference not found in your scope", "INVALID_REFERENCE")
    if preference.erasure == "REDACTED":
        raise conflict("INVALID_STATE", "This address was erased")
    if values["captured"] > utc_now():
        raise field_error("captured", "This time is in the future")
    values["branch_id"] = user.branch_id


async def _of_preference(db, user, rows):
    found = {p.id: p for p in (await db.execute(select(Preference).where(Preference.id.in_({r.preference_id for r in rows})))).scalars()}
    channels = {c.id: c for c in (await db.execute(select(Channel).where(Channel.id.in_({p.channel_id for p in found.values()})))).scalars()}
    people = await names(db, Contact.id, Contact.full_name, {c.contact_id for c in channels.values()})
    return [
        {"purpose": p.purpose, "medium": c.medium, "contact_name": people.get(c.contact_id)}
        for p, c in ((found[r.preference_id], channels[found[r.preference_id].channel_id]) for r in rows)
    ]


proofs = Resource(
    path="proofs", model=Proof, module="cns", label="Proof", api="API-CNS-008–010", versioned=False, fields=("preference_id", "evidence_ref", "captured"),
    search=(Proof.evidence_ref,), filters={"preference_id": Proof.preference_id}, sorts=("captured",), default_sort="-captured", create=ProofCreate,
    scope=in_preference(Proof.preference_id), before_create=_new_proof, enrich=_of_preference,
)
withdrawals = Resource(
    path="withdrawals", model=Withdrawal, module="cns", label="Withdrawal", api="API-CNS-011–012", versioned=False,
    fields=("preference_id", "received", "origin"), search=(Withdrawal.origin,), filters={"preference_id": Withdrawal.preference_id},
    sorts=("received",), default_sort="-received", scope=in_preference(Withdrawal.preference_id), enrich=_of_preference,
)


# ------------------------------------------------------------------ holds (API-CNS-013 to 017)
class HoldCreate(Body):
    contact_id: uuid.UUID
    reason: Text255
    review_on: date


class HoldUpdate(Versioned):
    reason: Optional[Text255] = None
    review_on: Optional[date] = None


async def _person(db: AsyncSession, user: CurrentUser, contact_id: uuid.UUID) -> Contact:
    """The surviving contact, locked against a simultaneous erasure or merge."""
    stmt = select(Contact).where(Contact.id == contact_id, Contact.id.in_(_visible_contacts(user)))
    contact = (await db.execute(stmt)).scalar_one_or_none()
    if contact is None:
        raise field_error("contact_id", "Contact not found in your scope", "INVALID_REFERENCE")
    survivor = (await contact_service.resolve(db, contact)).id
    contact = (await db.execute(select(Contact).where(Contact.id == survivor).with_for_update().execution_options(populate_existing=True))).scalar_one()
    if contact.redacted_at:
        raise conflict("INVALID_STATE", "This contact was erased")
    return contact


def _review_date(value: date) -> None:
    if value < local_today():
        raise field_error("review_on", "Choose today or a later date")


async def _new_hold(db, user, values):
    _review_date(values["review_on"])
    values["contact_id"] = (await _person(db, user, values["contact_id"])).id


async def _edit_hold(db, user, row, changes):
    if row.released_at:
        raise conflict("INVALID_STATE", "This hold was released. Create a new one instead.")
    if "review_on" in changes:
        _review_date(changes["review_on"])


async def _contact_names(db, user, rows):
    people = await names(db, Contact.id, Contact.full_name, {r.contact_id for r in rows})
    return [{"contact_name": people.get(r.contact_id)} for r in rows]


async def _hold_names(db, user, rows):
    return [{**n, "state": "RELEASED" if r.released_at else "ACTIVE"} for n, r in zip(await _contact_names(db, user, rows), rows)]


def _hold_state(raw: str):
    if raw not in ("ACTIVE", "RELEASED"):
        raise field_error("filter", f"'{raw}' is not a valid value for state")
    return Hold.released_at.is_(None) if raw == "ACTIVE" else Hold.released_at.is_not(None)


holds = Resource(
    path="holds", model=Hold, module="cns", label="Hold", api="API-CNS-013–017", fields=("contact_id", "reason", "review_on", "released_at"),
    search=(Hold.reason, _name_of(Hold.contact_id)), filters={"contact_id": Hold.contact_id, "state": _hold_state}, sorts=("review_on",), default_sort="review_on",
    create=HoldCreate, update=HoldUpdate, scope=of_contact(Hold.contact_id), before_create=_new_hold, before_update=_edit_hold, enrich=_hold_names,
)
holds_router = APIRouter(prefix="/holds", tags=["Hold"], route_class=IdempotentRoute)


class ReleaseRequest(Versioned):
    reason: Text255


@holds_router.post("/{id}/release")
async def release(id: uuid.UUID, payload: ReleaseRequest, user: CurrentUser = Depends(can_manage), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """End a hold. Passing the review date does not do it: a person decides."""
    row = await holds.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.released_at:
        raise conflict("INVALID_STATE", "This hold was already released")
    row.released_at = utc_now()
    await _flush(db)
    await audit.record(db, user, "release", "holds", row.id, {"released_at": None}, dump(row, "released_at"), payload.reason)
    await commit(db)
    return ok(await holds.read_one(db, user, row))


# ------------------------------------------------------------------ privacy requests (API-CNS-018 to 024)
RequestType = Literal["ACCESS", "CORRECTION", "ERASURE"]


class RequestCreate(Body):
    contact_id: uuid.UUID
    request_type: RequestType
    deadline: date
    notes: Optional[Notes] = None


class RequestUpdate(Versioned):
    deadline: Optional[date] = None
    notes: Optional[Notes] = None


async def _new_request(db, user, values):
    if values["deadline"] < local_today():
        raise field_error("deadline", "Choose today or a later date")
    values["contact_id"] = (await _person(db, user, values["contact_id"])).id
    values.update(branch_id=user.branch_id, doc_no=await next_number(db, "PRQ", user.branch), doc_date=local_today(), status="OPEN")


async def _edit_request(db, user, row, changes):
    if row.status == "COMPLETED":
        raise conflict("INVALID_STATE", "This request is completed")


def _overdue(raw: str):
    late = (PrivacyRequest.status != "COMPLETED") & (PrivacyRequest.deadline < local_today())
    if raw.lower() not in ("true", "false"):
        raise field_error("filter", f"'{raw}' is not a valid value for overdue")
    return late if raw.lower() == "true" else ~late


def _downloadable(row: PrivacyRequest) -> bool:
    fresh = row.completed_at is None or row.completed_at > utc_now() - timedelta(days=DOWNLOAD_DAYS)
    return row.request_type == "ACCESS" and row.status != "OPEN" and fresh


async def _request_names(db, user, rows):
    checkers = await user_names(db, {r.approved_by for r in rows})
    return [
        {
            **n, "verified_by_name": checkers.get(r.approved_by), "file_ready": _downloadable(r),
            "overdue": r.status != "COMPLETED" and r.deadline < local_today(),
        }
        for n, r in zip(await _contact_names(db, user, rows), rows)
    ]


privacy_requests = Resource(
    path="privacy-requests", model=PrivacyRequest, module="cns", label="Privacy request", api="API-CNS-018–024",
    fields=("doc_no", "doc_date", "status", "contact_id", "request_type", "deadline", "identity_check", "deferred_at", "completed_at", "notes"),
    search=(PrivacyRequest.doc_no, _name_of(PrivacyRequest.contact_id)),
    filters={"status": PrivacyRequest.status, "request_type": PrivacyRequest.request_type, "contact_id": PrivacyRequest.contact_id, "overdue": _overdue},
    sorts=("doc_no", "doc_date", "deadline", "status"), default_sort="deadline", create=RequestCreate, update=RequestUpdate,
    scope=of_contact(PrivacyRequest.contact_id), before_create=_new_request, before_update=_edit_request, enrich=_request_names,
)
requests_router = APIRouter(prefix="/privacy-requests", tags=["Privacy request"], route_class=IdempotentRoute)


class VerifyRequest(Versioned):
    identity_check: Text255


@requests_router.post("/{id}/verify")
async def verify(id: uuid.UUID, payload: VerifyRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-CNS-022, FR-084: record how the requester proved their identity."""
    row = await privacy_requests.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.status != "OPEN":
        raise conflict("INVALID_STATE", "This request was already verified")
    row.status, row.identity_check, row.approved_at, row.approved_by = "VERIFIED", payload.identity_check, utc_now(), user.id
    await _flush(db)
    await audit.record(db, user, "verify", "privacy_requests", row.id, {"status": "OPEN"}, {"status": "VERIFIED"}, payload.identity_check)
    await commit(db)
    return ok(await privacy_requests.read_one(db, user, row))


class CompleteRequest(Versioned):
    pass


@requests_router.post("/{id}/complete")
async def complete(id: uuid.UUID, payload: CompleteRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-CNS-023: finish once. An erasure is carried out here, by a second steward, unless a hold defers it."""
    row = await privacy_requests.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.status != "VERIFIED":
        raise conflict("INVALID_STATE", "Verify the requester's identity first" if row.status == "OPEN" else "This request is completed")
    outcome = "DONE"
    if row.request_type == "ERASURE":
        await _reviewer(row, user)
        outcome = await privacy.erase_contact(db, row.contact_id)
    if outcome == "DEFERRED":
        await _deferred(db, row)
    else:
        row.status, row.completed_at, row.completed_by, row.deferred_at = "COMPLETED", utc_now(), user.id, None
        if row.request_type == "ERASURE":
            row.notes = None
    await _flush(db)
    await audit.record(db, user, "complete", "privacy_requests", row.id, {"status": "VERIFIED"}, {"status": row.status, "outcome": outcome})
    await commit(db)
    return ok({**(await privacy_requests.read_one(db, user, row)), "outcome": outcome})


@requests_router.get("/{id}/download")
async def download(id: uuid.UUID, user: CurrentUser = Depends(can_manage), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """The person's data, put together on request and never stored. No file exists before verification (FR-084)."""
    ratelimit.check(f"export:{user.id}", get_settings().EXPORT_RATE_PER_MINUTE)
    row = await privacy_requests.fetch(db, user, id)
    if not _downloadable(row):
        raise conflict("INVALID_STATE", "The file is available for a verified access request, until 7 days after completion")
    data = await privacy.person_file(db, row.contact_id)
    await audit.record(db, user, "download", "privacy_requests", row.id)
    await db.commit()
    body = json.dumps({"request": row.doc_no, "prepared_at": utc_now().isoformat(), **data}, ensure_ascii=False, indent=2)
    return Response(body.encode(), media_type="application/json; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{row.doc_no}.json"', "Cache-Control": "no-store"})


routers = [
    build_router(preferences, preferences_router), build_router(proofs), build_router(withdrawals), build_router(holds, holds_router),
    build_router(privacy_requests, requests_router),
]
