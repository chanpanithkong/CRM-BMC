"""M11 Integration: imports, import rows, connectors, outbox and receipts."""
import csv
import io
import uuid
from datetime import timedelta
from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Depends, UploadFile
from fastapi.responses import Response
from pydantic import Field, StringConstraints, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import MASK
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error
from app.models.base import utc_now
from app.models.integration import Connector, Import, ImportRow, OutboxEvent, Receipt, StoredFile
from app.models.platform import BackgroundJobRun, JobFailure
from app.models.sales import Source
from app.services import audit, connectors as exchange, imports as import_service, migration, scan, security_alerts
from app.services.crud import Body, Money, Resource, Text255, Versioned, build_router, commit, dump, expect_version, ok, plain
from app.services.files import safe_cell, save_upload
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names
from app.services.numbering import local_today, next_number

files_router = APIRouter(prefix="/files", tags=["Import"])


@files_router.post("", status_code=201)
async def upload(file: UploadFile, user: CurrentUser = Depends(require_permission("int", "create")), db: AsyncSession = Depends(get_db)):
    """Store a CSV and return the file_key and digest that API-INT-002 needs."""
    limit = get_settings().MAX_IMPORT_BYTES
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise field_error("file", f"The file is larger than {limit // 1024 // 1024} MB", "FILE_TOO_LARGE")
    if not (file.filename or "").lower().endswith(".csv"):
        raise field_error("file", "Upload a .csv file", "INVALID_FILE")
    scan.require_text(data)
    try:
        await scan.scan(data)
    except scan.Infected as found:
        await security_alerts.alert(db, "infected_upload", "Infected file refused", f"{user.user.full_name}: {found}", "/audit-events")
        await db.commit()
        raise field_error("file", "The virus scanner found a threat in this file. It was not saved.", "FILE_REJECTED")
    row = await save_upload(db, file.filename or "upload.csv", data)
    await db.commit()
    return ok({"file_key": row.file_key, "digest": row.digest, "file_name": row.file_name, "size_bytes": row.size_bytes})


# ------------------------------------------------------------------ imports (API-INT-001 to 007)
Mapping = dict[Annotated[str, StringConstraints(max_length=40)], Text255]


Kind = Literal["CONTACTS", "DEALS", "AGREEMENTS", "CONSENT"]
Expected = dict[Literal["rows", "USD", "KHR"], Money]


def _mapping(value: Optional[dict[str, str]]) -> Optional[dict[str, str]]:
    if value and (unknown := set(value) - set(import_service.COLUMNS)):
        raise ValueError(f"Unknown fields: {', '.join(sorted(unknown))}")
    return value


class ImportCreate(Body):
    file_key: Text255
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: Text255
    kind: Kind = "CONTACTS"
    mapping: Mapping = Field(default_factory=dict)
    expected: Optional[Expected] = None  # Appendix L: the rows and amounts the source system says should be accepted
    notes: Optional[str] = Field(default=None, max_length=2000)
    _check = field_validator("mapping")(_mapping)


class ImportUpdate(Versioned):
    source: Optional[Text255] = None
    mapping: Optional[Mapping] = None
    expected: Optional[Expected] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    _check = field_validator("mapping")(_mapping)


def _expected(kind: str, values: dict[str, Any]) -> None:
    given = values.get("expected")
    if given and kind not in ("DEALS", "AGREEMENTS") and set(given) != {"rows"}:
        raise field_error("expected", "This kind of file has no amounts to compare")
    if given is not None:
        values["expected"] = {k: migration.number(v) for k, v in given.items()} or None


def _columns(kind: str, mapping: dict[str, str]) -> None:
    if unknown := set(mapping) - {c for part in import_service.FIELDS[kind] for c in part}:
        raise field_error("mapping", f"Unknown fields: {', '.join(sorted(unknown))}")


async def _new_import(db, user, values):
    _columns(values["kind"], values["mapping"])
    _expected(values["kind"], values)
    stored = (await db.execute(select(StoredFile).where(StoredFile.file_key == values["file_key"]))).scalar_one_or_none()
    if stored is None:
        raise field_error("file_key", "Upload the file first", "INVALID_REFERENCE")
    if stored.digest != values["digest"]:
        raise field_error("digest", "The digest does not match the uploaded file", "DIGEST_MISMATCH")
    values.update(branch_id=user.branch_id, doc_no=await next_number(db, "IMP", user.branch), doc_date=local_today(), status="STAGED")


async def _edit_import(db, user, row, changes):
    # The expected totals may still be corrected after the check has shown the difference.
    if row.status != "STAGED" and (row.status != "VALIDATED" or set(changes) - {"expected", "notes"}):
        raise conflict("INVALID_STATE", "Only a staged import can be edited")
    _columns(row.kind, changes.get("mapping", {}))
    _expected(row.kind, changes)


async def _prior_batches(db, user, rows):
    """FR-124: the most recent earlier batch with the same checksum."""
    stmt = select(Import).where(Import.digest.in_({r.digest for r in rows})).order_by(Import.created_at.desc())
    same = (await db.execute(stmt)).scalars().all()
    out = []
    for r in rows:
        prior = next((p for p in same if p.digest == r.digest and p.id != r.id and p.created_at < r.created_at), None)
        out.append({"prior_batch": {"id": str(prior.id), "doc_no": prior.doc_no, "status": prior.status} if prior else None, "differences": migration.differences(r) if r.status != "STAGED" else {}})
    return out


imports = Resource(
    path="imports", model=Import, module="int", label="Import", api="API-INT-001–007",
    fields=("doc_no", "doc_date", "status", "kind", "file_key", "digest", "source", "mapping", "expected", "totals", "notes", "total_rows", "valid_rows", "inserted_rows"),
    search=(Import.doc_no, Import.source), filters={"status": Import.status, "kind": Import.kind, "source": Import.source, "digest": Import.digest},
    sorts=("doc_no", "doc_date", "status"), create=ImportCreate, update=ImportUpdate, before_create=_new_import, before_update=_edit_import,
    enrich=_prior_batches, duplicate=("DUPLICATE_FILE_KEY", "This upload already belongs to an import"),
)
imports_router = APIRouter(prefix="/imports", tags=["Import"], route_class=IdempotentRoute)


class ImportAction(Versioned):
    pass


@imports_router.post("/{id}/validate")
async def validate_import(
    id: uuid.UUID, payload: ImportAction, user: CurrentUser = Depends(require_permission("int", "manage")), db: AsyncSession = Depends(get_db)  # noqa: A002
):
    """API-INT-006, BR-INT-02: dry run. Writes row results only."""
    imp = await imports.fetch(db, user, id, lock=True)
    expect_version(imp, payload.row_version, None)
    if imp.status != "STAGED":
        raise conflict("INVALID_STATE", "Only a staged import can be validated")
    _, rows = await import_service.load_rows(db, imp)
    checked = await import_service.check_rows(db, imp, rows)
    await import_service.store_results(db, imp, checked)
    imp.status, imp.submitted_at, imp.submitted_by = "VALIDATED", utc_now(), user.id
    await db.flush()
    await audit.record(db, user, "validate", "imports", imp.id, {"status": "STAGED"}, {"status": "VALIDATED", "total_rows": imp.total_rows, "valid_rows": imp.valid_rows, "totals": imp.totals})
    await commit(db)
    errors = [{"row_no": c.row_no, "error_code": c.code} for c in checked if c.code != import_service.OK]
    return ok({**(await imports.read_one(db, user, imp)), "errors": errors[:500]})


@imports_router.post("/{id}/commit")
async def commit_import(
    id: uuid.UUID, payload: ImportAction, user: CurrentUser = Depends(require_permission("int", "manage")), db: AsyncSession = Depends(get_db)  # noqa: A002
):
    """API-INT-005, BR-INT-01: insert valid rows once. Repeating a finished commit inserts nothing."""
    imp = await imports.fetch(db, user, id, lock=True)
    if imp.status == "COMMITTED":
        return ok({**(await imports.read_one(db, user, imp)), "inserted_now": 0})
    expect_version(imp, payload.row_version, None)
    if imp.status != "VALIDATED":
        raise conflict("INVALID_STATE", "Validate the import before committing it")
    _, rows = await import_service.load_rows(db, imp)
    # Data may have changed since the preview, so every row is checked again inside this transaction.
    checked = await import_service.check_rows(db, imp, rows)
    try:
        await import_service.store_results(db, imp, checked)
        if differs := migration.differences(imp):
            raise conflict("CONTROL_TOTALS_DIFFER", "The file does not add up to the expected totals. Nothing was imported.", details=[
                {"field": k, "message_en": f"Expected {d['expected']}, found {d['found']}"} for k, d in differs.items()])
        imp.inserted_rows = await import_service.insert_rows(db, imp, checked, user.id)
        imp.status, imp.completed_at, imp.completed_by = "COMMITTED", utc_now(), user.id
        await db.flush()
    except IntegrityError:
        raise conflict("CONCURRENT_IMPORT", "Another import added some of these records at the same time. Nothing was saved; commit again.")
    await audit.record(db, user, "commit", "imports", imp.id, {"status": "VALIDATED"}, {"status": "COMMITTED", "kind": imp.kind, "inserted_rows": imp.inserted_rows, "totals": imp.totals})
    await commit(db)
    return ok({**(await imports.read_one(db, user, imp)), "inserted_now": imp.inserted_rows})


@imports_router.get("/{id}/rejected")
async def rejected_rows(id: uuid.UUID, user: CurrentUser = Depends(require_permission("int", "manage")), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """INT-04: the rejected rows as a CSV to correct and upload again."""
    imp = await imports.fetch(db, user, id)
    if imp.status == "STAGED":
        raise conflict("INVALID_STATE", "Validate the import first")
    header, rows = await import_service.load_rows(db, imp)
    stmt = select(ImportRow).where(ImportRow.import_id == imp.id, ImportRow.error_code != import_service.OK).order_by(ImportRow.row_no)
    bad = (await db.execute(stmt)).scalars().all()
    buf = io.StringIO(newline="")
    out = csv.writer(buf)
    out.writerow(["row_no", "error_code", *map(safe_cell, header)])
    out.writerows([r.row_no, r.error_code, *(safe_cell(rows[r.row_no - 1].get(h, "")) for h in header)] for r in bad)
    await audit.record(db, user, "export", "imports", imp.id, after={"rejected_rows": len(bad)})
    await db.commit()
    return Response(
        buf.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{imp.doc_no}-rejected.csv"'},
    )


# ------------------------------------------------------------------ import rows (API-INT-008 to 010)
async def _row_names(db, user, rows):
    docs = await names(db, Import.id, Import.doc_no, {r.import_id for r in rows})
    return [{"import_no": docs.get(r.import_id)} for r in rows]


import_rows = Resource(
    path="import-rows", model=ImportRow, module="int", label="Import row", api="API-INT-008–010", fields=("import_id", "row_no", "error_code", "raw_ref"),
    search=(ImportRow.error_code, ImportRow.raw_ref), filters={"import_id": ImportRow.import_id, "error_code": ImportRow.error_code, "row_no": ImportRow.row_no},
    sorts=("row_no", "error_code"), enrich=_row_names,
)


# ------------------------------------------------------------------ connectors (API-INT-011 to 015)
# Won deals go to BILLING. ENQUIRIES (a website form) and MESSAGES (a message service) report to this app.
Purpose = Literal["BILLING", "ENQUIRIES", "MESSAGES", "OTHER"]
Url = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


def _url(value: Optional[str]) -> Optional[str]:
    if value and (problem := exchange.url_problem(value)):
        raise ValueError(problem)
    return value


class ConnectorCreate(Body):
    provider: Text255
    secret_ref: Text255
    purpose: Purpose = "OTHER"
    endpoint_url: Optional[Url] = None
    source_id: Optional[uuid.UUID] = None
    _check = field_validator("endpoint_url")(_url)


class ConnectorUpdate(Versioned):
    provider: Optional[Text255] = None
    secret_ref: Optional[Text255] = None
    purpose: Optional[Purpose] = None
    endpoint_url: Optional[Url] = None
    source_id: Optional[uuid.UUID] = None
    _check = field_validator("endpoint_url")(_url)


async def _check_connector(db: AsyncSession, purpose: str, source_id: Optional[uuid.UUID]) -> None:
    if purpose == "ENQUIRIES" and source_id is None:
        raise field_error("source_id", "Choose the lead source these enquiries belong to")
    if source_id and (await db.execute(select(Source.id).where(Source.id == source_id))).scalar_one_or_none() is None:
        raise field_error("source_id", "Source not found", "INVALID_REFERENCE")


async def _new_connector(db, user, values):
    await _check_connector(db, values["purpose"], values.get("source_id"))


async def _edit_connector(db, user, row, changes):
    await _check_connector(db, changes.get("purpose", row.purpose), changes.get("source_id", row.source_id))


async def _mask_secret(db, user, rows) -> list[dict[str, Any]]:
    labels = await names(db, Source.id, Source.label, {r.source_id for r in rows})
    base = f"{get_settings().PUBLIC_URL.rstrip('/')}{get_settings().API_V1_PREFIX}"
    return [
        {
            "secret_ref": MASK, "has_signing_secret": r.signing_secret is not None, "source_label": labels.get(r.source_id),  # FR-128
            "incoming_url": f"{base}/{'enquiries' if r.purpose == 'ENQUIRIES' else 'callbacks'}/{exchange.key_of(r)}",
        }
        for r in rows
    ]


connectors = Resource(
    path="connectors", model=Connector, module="int", label="Connector", api="API-INT-011–015", fields=("provider", "secret_ref", "purpose", "endpoint_url", "source_id"),
    search=(Connector.provider,), filters={"provider": Connector.provider}, sorts=("provider",), create=ConnectorCreate, update=ConnectorUpdate,
    enrich=_mask_secret, before_create=_new_connector, before_update=_edit_connector,
)
# No Idempotency-Key here: a replay would need the secret kept in readable form.
secrets_router = APIRouter(prefix="/connectors", tags=["Connector"])


class ConnectorAction(Versioned):
    pass


@secrets_router.post("/{id}/new-secret")
async def new_signing_secret(
    id: uuid.UUID, payload: ConnectorAction, response: Response, user: CurrentUser = Depends(require_permission("int", "manage")), db: AsyncSession = Depends(get_db)  # noqa: A002
):
    """INT-05: shown once. The previous secret stops working at once."""
    row = await connectors.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    replaced = row.signing_secret is not None
    row.signing_secret = exchange.new_secret()
    await db.flush()
    await audit.record(db, user, "new_secret", "connectors", row.id, {"signing_key_set": replaced}, {"signing_key_set": True})
    await commit(db)
    response.headers["Cache-Control"] = "no-store"
    return ok({**(await connectors.read_one(db, user, row)), "signing_secret": row.signing_secret})


# ------------------------------------------------------------------ outbox and receipts (API-INT-016 to 020)
async def _providers(db, user, rows):
    found = await names(db, Connector.id, Connector.provider, {r.connector_id for r in rows})
    return [{"provider": found.get(r.connector_id)} for r in rows]


async def _outbox_extra(db, user, rows):
    """INT-03: a delivered event is confirmed once billing reports back with its key."""
    wanted = (Receipt.connector_id.in_({r.connector_id for r in rows}), Receipt.event_key.in_({r.event_key for r in rows}))
    seen = {(c, k): at for c, k, at in (await db.execute(select(Receipt.connector_id, Receipt.event_key, Receipt.received).where(*wanted))).all()}
    connected = {i for i in (await db.execute(select(Connector.id).where(exchange.connected()))).scalars()}
    out = []
    for p, r in zip(await _providers(db, user, rows), rows):
        at = seen.get((r.connector_id, r.event_key))
        state = "CONFIRMED" if at else "DELIVERED" if r.delivered_at else "PENDING"
        out.append({**p, "state": state, "confirmed_at": plain(at), "not_connected": r.delivered_at is None and r.connector_id not in connected})
    return out


outbox = Resource(
    path="outbox", model=OutboxEvent, module="int", label="Outbox event", api="API-INT-016–018",
    fields=("connector_id", "event_key", "payload_ref", "attempts", "next_attempt_at", "delivered_at", "last_error"),
    search=(OutboxEvent.event_key,), filters={"connector_id": OutboxEvent.connector_id}, sorts=("event_key", "next_attempt_at"), enrich=_outbox_extra,
)
outbox_router = APIRouter(prefix="/outbox", tags=["Outbox event"], route_class=IdempotentRoute)


@outbox_router.post("/{id}/retry")
async def retry_event(id: uuid.UUID, payload: ConnectorAction, user: CurrentUser = Depends(require_permission("int", "manage")), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """Do not wait for the next attempt time, for example after correcting the address."""
    row = await outbox.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.delivered_at:
        raise conflict("INVALID_STATE", "This event was already delivered")
    row.next_attempt_at = utc_now()
    await db.flush()
    await audit.record(db, user, "retry", "outbox", row.id, after={"event_key": row.event_key, "attempts": row.attempts})
    await commit(db)
    return ok(await outbox.read_one(db, user, row))


jobs_router = APIRouter(prefix="/jobs", tags=["Background work"])


@jobs_router.get("")
async def background_work(user: CurrentUser = Depends(require_permission("int", "manage")), db: AsyncSession = Depends(get_db)):
    """NFR-16: what is failing now, and the daily jobs of the last week."""
    failing = (await db.execute(select(JobFailure).order_by(JobFailure.job_name))).scalars()
    recent = select(BackgroundJobRun).where(BackgroundJobRun.run_on > local_today() - timedelta(days=7)).order_by(BackgroundJobRun.ran_at.desc(), BackgroundJobRun.job_name)
    return ok({
        "failing": [dump(f, "id", "job_name", "failures", "last_error", "last_failed_at", "next_attempt_at") for f in failing],
        "runs": [dump(r, "id", "job_name", "run_on", "status", "summary", "ran_at") for r in (await db.execute(recent)).scalars()],
    })


receipts = Resource(
    path="receipts", model=Receipt, module="int", label="Receipt", api="API-INT-019–020", versioned=False, fields=("connector_id", "event_key", "received"),
    search=(Receipt.event_key,), filters={"connector_id": Receipt.connector_id}, sorts=("event_key", "received"), enrich=_providers,
)

routers = [
    files_router, build_router(imports, imports_router), build_router(import_rows), secrets_router, build_router(connectors), build_router(outbox, outbox_router), build_router(receipts), jobs_router,
]
