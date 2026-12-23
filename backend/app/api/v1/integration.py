"""M11 Integration: imports, import rows, connectors, outbox and receipts."""
import csv
import io
import uuid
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
from app.services import audit, imports as import_service
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, expect_version, ok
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
    row = await save_upload(db, file.filename or "upload.csv", data)
    await db.commit()
    return ok({"file_key": row.file_key, "digest": row.digest, "file_name": row.file_name, "size_bytes": row.size_bytes})


# ------------------------------------------------------------------ imports (API-INT-001 to 007)
Mapping = dict[Annotated[str, StringConstraints(max_length=40)], Text255]


def _mapping(value: Optional[dict[str, str]]) -> Optional[dict[str, str]]:
    if value and (unknown := set(value) - set(import_service.COLUMNS)):
        raise ValueError(f"Unknown fields: {', '.join(sorted(unknown))}")
    return value


class ImportCreate(Body):
    file_key: Text255
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: Text255
    mapping: Mapping = Field(default_factory=dict)
    notes: Optional[str] = Field(default=None, max_length=2000)
    _check = field_validator("mapping")(_mapping)


class ImportUpdate(Versioned):
    source: Optional[Text255] = None
    mapping: Optional[Mapping] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    _check = field_validator("mapping")(_mapping)


async def _new_import(db, user, values):
    stored = (await db.execute(select(StoredFile).where(StoredFile.file_key == values["file_key"]))).scalar_one_or_none()
    if stored is None:
        raise field_error("file_key", "Upload the file first", "INVALID_REFERENCE")
    if stored.digest != values["digest"]:
        raise field_error("digest", "The digest does not match the uploaded file", "DIGEST_MISMATCH")
    values.update(branch_id=user.branch_id, doc_no=await next_number(db, "IMP", user.branch), doc_date=local_today(), status="STAGED")


async def _edit_import(db, user, row, changes):
    if row.status != "STAGED":
        raise conflict("INVALID_STATE", "Only a staged import can be edited")


async def _prior_batches(db, user, rows):
    """FR-124: the most recent earlier batch with the same checksum."""
    stmt = select(Import).where(Import.digest.in_({r.digest for r in rows})).order_by(Import.created_at.desc())
    same = (await db.execute(stmt)).scalars().all()
    out = []
    for r in rows:
        prior = next((p for p in same if p.digest == r.digest and p.id != r.id and p.created_at < r.created_at), None)
        out.append({"prior_batch": {"id": str(prior.id), "doc_no": prior.doc_no, "status": prior.status} if prior else None})
    return out


imports = Resource(
    path="imports", model=Import, module="int", label="Import", api="API-INT-001–007",
    fields=("doc_no", "doc_date", "status", "file_key", "digest", "source", "mapping", "notes", "total_rows", "valid_rows", "inserted_rows"),
    search=(Import.doc_no, Import.source), filters={"status": Import.status, "source": Import.source, "digest": Import.digest},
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
    await audit.record(db, user, "validate", "imports", imp.id, {"status": "STAGED"}, {"status": "VALIDATED", "total_rows": imp.total_rows, "valid_rows": imp.valid_rows})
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
        imp.inserted_rows = await import_service.insert_contacts(db, imp, checked)
        imp.status, imp.completed_at, imp.completed_by = "COMMITTED", utc_now(), user.id
        await db.flush()
    except IntegrityError:
        raise conflict("CONCURRENT_IMPORT", "Another import added some of these records at the same time. Nothing was saved; commit again.")
    await audit.record(db, user, "commit", "imports", imp.id, {"status": "VALIDATED"}, {"status": "COMMITTED", "inserted_rows": imp.inserted_rows})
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
Purpose = Literal["BILLING", "OTHER"]  # won deals are sent to billing connectors (INT-03)


class ConnectorCreate(Body):
    provider: Text255
    secret_ref: Text255
    purpose: Purpose = "OTHER"


class ConnectorUpdate(Versioned):
    provider: Optional[Text255] = None
    secret_ref: Optional[Text255] = None
    purpose: Optional[Purpose] = None


async def _mask_secret(db, user, rows) -> list[dict[str, Any]]:
    return [{"secret_ref": MASK} for _ in rows]  # FR-128


connectors = Resource(
    path="connectors", model=Connector, module="int", label="Connector", api="API-INT-011–015", fields=("provider", "secret_ref", "purpose"),
    search=(Connector.provider,), filters={"provider": Connector.provider}, sorts=("provider",), create=ConnectorCreate, update=ConnectorUpdate,
    enrich=_mask_secret,
)


# ------------------------------------------------------------------ outbox and receipts (API-INT-016 to 020)
async def _providers(db, user, rows):
    found = await names(db, Connector.id, Connector.provider, {r.connector_id for r in rows})
    return [{"provider": found.get(r.connector_id)} for r in rows]


async def _outbox_extra(db, user, rows):
    return [{**p, "state": "DELIVERED" if r.delivered_at else "PENDING"} for p, r in zip(await _providers(db, user, rows), rows)]


outbox = Resource(
    path="outbox", model=OutboxEvent, module="int", label="Outbox event", api="API-INT-016–018",
    fields=("connector_id", "event_key", "payload_ref", "attempts", "next_attempt_at", "delivered_at", "last_error"),
    search=(OutboxEvent.event_key,), filters={"connector_id": OutboxEvent.connector_id}, sorts=("event_key", "next_attempt_at"), enrich=_outbox_extra,
)
receipts = Resource(
    path="receipts", model=Receipt, module="int", label="Receipt", api="API-INT-019–020", versioned=False, fields=("connector_id", "event_key", "received"),
    search=(Receipt.event_key,), filters={"connector_id": Receipt.connector_id}, sorts=("event_key", "received"), enrich=_providers,
)

routers = [
    files_router, build_router(imports, imports_router), build_router(import_rows), build_router(connectors), build_router(outbox), build_router(receipts),
]
