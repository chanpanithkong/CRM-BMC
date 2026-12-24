"""M12 Governance: audit events, exports, rate cards, tax codes and retention rules."""
import csv
import io
import json
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error, forbidden, not_found
from app.models.access import Membership, User
from app.models.base import utc_now
from app.models.governance import AuditEvent, Export, RateCard, RetentionRule, TaxCode
from app.services import audit, retention, security_alerts
from app.services.crud import Body, Resource, Text255, UtcDatetime, Versioned, build_router, commit, ok
from app.services.files import new_key, safe_cell
from app.services.idempotency import IdempotentRoute
from app.services.lookup import user_names
from app.services.numbering import local_today
from app.services.storage_service import load_object, store_object


# ------------------------------------------------------------------ audit events (API-AUD-001 to 004)
async def _actors(db, user, rows):
    people = await user_names(db, {r.actor_id for r in rows})
    return [{"actor_name": people.get(r.actor_id, "System")} for r in rows]


async def _event_detail(db, user, row, data):
    data.update(before=row.before, after=row.after, prev_hash=row.prev_hash, row_hash=row.row_hash)


audit_events = Resource(
    path="audit-events", model=AuditEvent, module="aud", label="Audit event", api="API-AUD-001–004", versioned=False,
    fields=("actor_id", "action", "object_ref", "correlation_id", "role_code", "ip_address", "reason", "seq"),
    search=(AuditEvent.action, AuditEvent.object_ref, AuditEvent.correlation_id),
    filters={"actor_id": AuditEvent.actor_id, "action": AuditEvent.action, "object_ref": AuditEvent.object_ref, "correlation_id": AuditEvent.correlation_id},
    sorts=("action", "seq"), default_sort="-seq", enrich=_actors, detail=_event_detail,
)
audit_router = APIRouter(prefix="/audit-events", tags=["Audit event"], route_class=IdempotentRoute)


@audit_router.post("/{id}/inspect")
async def inspect_event(id: uuid.UUID, user: CurrentUser = Depends(require_permission("aud", "view")), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-AUD-003, BR-AUD-01: the masked evidence plus a check that the stored event was not altered."""
    event = await audit_events.fetch(db, user, id)
    data = {**(await audit_events.read_one(db, user, event)), "intact": audit.is_intact(event)}
    await audit.record(db, user, "inspect", "audit_events", event.id)
    await db.commit()
    return ok(data)


class ExtractRequest(Body):
    export_id: uuid.UUID


async def _own_export(db: AsyncSession, user: CurrentUser, export_id: uuid.UUID, lock: bool = False) -> Export:
    """FR-138 and BR-AUD-02: the original requester only, and only until the expiry time."""
    stmt = select(Export).where(Export.id == export_id, Export.requester_id == user.id)
    row = (await db.execute(stmt.with_for_update() if lock else stmt)).scalar_one_or_none()
    if row is None:
        raise not_found("Export")
    if utc_now() >= row.expires_at:
        raise conflict("EXPORT_EXPIRED", "This export has expired. Ask an administrator for a new approval.", "ការនាំចេញនេះផុតកំណត់ហើយ")
    return row


@audit_router.post("/{id}/export")
async def extract_evidence(
    id: uuid.UUID, payload: ExtractRequest, user: CurrentUser = Depends(require_permission("aud", "export")), db: AsyncSession = Depends(get_db)  # noqa: A002
):
    """API-AUD-004, BR-AUD-02: write the approved time window to a file. The event anchors the request."""
    await ratelimit.check(f"export:{user.id}", get_settings().EXPORT_RATE_PER_MINUTE)
    event = await audit_events.fetch(db, user, id)
    grant = await _own_export(db, user, payload.export_id, lock=True)
    if not grant.window_from <= event.created_at < grant.window_to:
        raise field_error("export_id", "This event is outside the approved time window", "OUTSIDE_WINDOW")
    if grant.file_key is None:
        stmt = select(AuditEvent).where(AuditEvent.created_at >= grant.window_from, AuditEvent.created_at < grant.window_to).order_by(AuditEvent.seq)
        events = (await db.execute(stmt)).scalars().all()
        people = await user_names(db, {e.actor_id for e in events})
        buf = io.StringIO(newline="")
        out = csv.writer(buf)
        out.writerow(["seq", "created_at", "actor", "role", "action", "object_ref", "correlation_id", "ip_address", "reason", "before", "after", "row_hash"])
        for e in events:
            changes = [json.dumps(v, ensure_ascii=False, sort_keys=True) if v else "" for v in (e.before, e.after)]
            out.writerow([safe_cell(c) for c in (
                e.seq, e.created_at.isoformat(), people.get(e.actor_id, "System"), e.role_code, e.action, e.object_ref, e.correlation_id, e.ip_address or "",
                e.reason or "", *changes, e.row_hash,
            )])
        key = new_key(db, "exports")
        grant.storage_backend = await store_object(key, buf.getvalue().encode("utf-8-sig"), "text/csv")
        grant.file_key, grant.row_count = key, len(events)
        await db.flush()
        await audit.record(db, user, "export", "exports", grant.id, after={"rows": len(events)}, reason=grant.purpose)
        await security_alerts.exported(db, user.user.full_name, "audit events", len(events))
        await commit(db)
    return ok({**(await audit_events.read_one(db, user, event)), "export_id": str(grant.id), "row_count": grant.row_count})


# ------------------------------------------------------------------ exports (API-AUD-005 to 009)
class ExportCreate(Body):
    requester_id: uuid.UUID
    purpose: Text255
    expires_at: UtcDatetime
    window_from: UtcDatetime
    window_to: UtcDatetime


class ExportUpdate(Versioned):
    purpose: Optional[Text255] = None
    expires_at: Optional[UtcDatetime] = None


async def _new_export(db, user, values):
    if values["requester_id"] == user.id:  # SEC-09
        raise forbidden("You cannot approve an export for yourself", "SELF_APPROVAL")
    auditors = select(Membership.user_id).where(Membership.role == rbac.AUDITOR, Membership.active)
    stmt = select(User.id).where(User.id == values["requester_id"], User.active, User.id.in_(auditors))
    if (await db.execute(stmt)).scalar_one_or_none() is None:
        raise field_error("requester_id", "The requester must be an active audit reviewer", "INVALID_REFERENCE")
    if values["expires_at"] <= utc_now():
        raise field_error("expires_at", "Choose a time in the future")
    if values["window_to"] <= values["window_from"]:
        raise field_error("window_to", "The window must end after it starts")


async def _edit_export(db, user, row, changes):
    if row.file_key is not None:
        raise conflict("INVALID_STATE", "The evidence was already extracted; create a new approval instead")
    if "expires_at" in changes and changes["expires_at"] <= utc_now():
        raise field_error("expires_at", "Choose a time in the future")


async def _export_extra(db, user, rows):
    people = await user_names(db, {r.requester_id for r in rows})
    now = utc_now()
    return [
        {"requester_name": people.get(r.requester_id), "state": "EXPIRED" if r.expires_at <= now else "READY" if r.file_key else "APPROVED"} for r in rows
    ]


exports = Resource(
    path="exports", model=Export, module="aud", label="Export", api="API-AUD-005–009",
    fields=("requester_id", "purpose", "expires_at", "window_from", "window_to", "row_count"), search=(Export.purpose,),
    filters={"requester_id": Export.requester_id}, sorts=("expires_at", "purpose"), create=ExportCreate, update=ExportUpdate,
    scope=lambda stmt, user: stmt if user.role == rbac.ADMIN else stmt.where(Export.requester_id == user.id),
    before_create=_new_export, before_update=_edit_export, enrich=_export_extra,
)
exports_router = APIRouter(prefix="/exports", tags=["Export"], route_class=IdempotentRoute)


@exports_router.get("/{id}/download")
async def download(id: uuid.UUID, user: CurrentUser = Depends(require_permission("aud", "export")), db: AsyncSession = Depends(get_db)):  # noqa: A002
    grant = await _own_export(db, user, id)
    if grant.file_key is None:
        raise conflict("INVALID_STATE", "Extract the evidence from an audit event first")
    data = await load_object(grant.file_key, grant.storage_backend or "LOCAL")
    if data is None:
        raise conflict("FILE_UNAVAILABLE", "The export file is no longer available")
    await audit.record(db, user, "download", "exports", grant.id, reason=grant.purpose)
    await db.commit()
    return Response(data, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="audit-{grant.id}.csv"', "Cache-Control": "no-store"})


# ------------------------------------------------------------------ rate cards (API-AUD-010 to 014)
class RateCreate(Body):
    effective: date
    khr_per_usd: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)]


class RateUpdate(Versioned):
    khr_per_usd: Optional[Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)]] = None


async def _edit_dated(db, user, row, changes):
    """Past versions explain past documents, so they are corrected by a new version, not rewritten."""
    if row.effective < local_today():
        raise conflict("INVALID_STATE", "This version is already in the past. Add a new one instead.")


rate_cards = Resource(
    path="rate-cards", model=RateCard, module="aud", label="Rate card", api="API-AUD-010–014", fields=("effective", "khr_per_usd"),
    sorts=("effective",), default_sort="-effective", create=RateCreate, update=RateUpdate, before_update=_edit_dated,
    duplicate=("DUPLICATE_EFFECTIVE_DATE", "A rate already exists for this date"),
)


# ------------------------------------------------------------------ tax codes (API-AUD-015 to 019)
Percent = Annotated[Decimal, Field(ge=0, le=100, decimal_places=4)]


class TaxCreate(Body):
    label: Text255
    percent: Percent
    effective: date


class TaxUpdate(Versioned):
    percent: Optional[Percent] = None


async def _new_tax(db, user, values):
    stmt = select(TaxCode.id).where(func.lower(TaxCode.label) == values["label"].lower(), TaxCode.effective == values["effective"])
    if (await db.execute(stmt.limit(1))).scalar_one_or_none():
        raise conflict(*tax_codes.duplicate)


tax_codes = Resource(
    path="tax-codes", model=TaxCode, module="aud", label="Tax code", api="API-AUD-015–019", fields=("label", "percent", "effective"),
    search=(TaxCode.label,), filters={"label": TaxCode.label}, sorts=("label", "effective"), default_sort="label", create=TaxCreate, update=TaxUpdate,
    before_create=_new_tax, before_update=_edit_dated, duplicate=("DUPLICATE_TAX_VERSION", "This tax code already has a version for this date"),
)


# ------------------------------------------------------------------ retention rules (API-AUD-020 to 024)
class RetentionCreate(Body):
    category: Literal["exports", "imports", "notifications", "contacts"]
    days: int = Field(ge=1, le=36500)


class RetentionUpdate(Versioned):
    days: Optional[int] = Field(default=None, ge=1, le=36500)


async def _retention_detail(db, user, row, data):
    data["preview"] = await retention.preview(db, row)


retention_rules = Resource(
    path="retention-rules", model=RetentionRule, module="aud", label="Retention rule", api="API-AUD-020–024", fields=("category", "days"),
    search=(RetentionRule.category,), filters={"category": RetentionRule.category}, sorts=("category", "days"), default_sort="category",
    create=RetentionCreate, update=RetentionUpdate, detail=_retention_detail, duplicate=("DUPLICATE_CATEGORY", "This category already has a rule"),
)

routers = [
    build_router(audit_events, audit_router), build_router(exports, exports_router), build_router(rate_cards), build_router(tax_codes),
    build_router(retention_rules),
]
