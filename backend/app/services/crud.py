"""The list/get/create/patch/history contract that every SRS resource shares (section 15).

A module describes a resource and supplies its rules as hooks; this file owns paging, filters,
scoping, optimistic locking, duplicate handling, auditing and masking.
"""
import inspect
import json
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Awaitable, Callable, Literal, Optional, Sequence

from fastapi import APIRouter, Depends, Header, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import Boolean, Select, Uuid, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error, not_found, stale_version
from app.models.governance import AuditEvent
from app.services import audit
from app.services.idempotency import IdempotentRoute


class Body(BaseModel):
    """Unknown fields are rejected, so clients cannot set server-owned values (SEC-20, SEC-21)."""

    model_config = ConfigDict(extra="forbid")


class Versioned(Body):
    row_version: Optional[int] = None


Text255 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Notes = Annotated[str, Field(max_length=2000)]
Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=4)]
Currency = Literal["USD", "KHR"]


def _aware(v: datetime) -> datetime:
    if v.tzinfo is None:
        raise ValueError("Include a timezone offset, for example 2026-12-31T17:00:00Z")
    return v


UtcDatetime = Annotated[datetime, AfterValidator(_aware)]


MAX_COUNTED = 10_000


def ok(data: Any, **meta: int) -> dict[str, Any]:
    return {"success": True, "data": data, **({"meta": meta} if meta else {})}


class ReadyJSON(JSONResponse):
    """For lists: the rows are JSON-ready already, so FastAPI need not inspect every value again (a third of the work per request)."""

    def render(self, content: Any) -> bytes:
        return json.dumps(content, ensure_ascii=False, allow_nan=False, separators=(",", ":"), default=jsonable_encoder).encode()


def plain(value: Any) -> Any:
    """JSON-ready value. Decimals become strings: money never passes through a float."""
    if isinstance(value, Decimal):
        text = format(value.normalize(), "f")
        return text
    if isinstance(value, (uuid.UUID, datetime, date)):
        return value.isoformat() if not isinstance(value, uuid.UUID) else str(value)
    return value


def dump(row: Any, *names: str) -> dict[str, Any]:
    return {n: plain(getattr(row, n)) for n in names}


STAMPS = ("id", "created_at", "updated_at", "row_version")
Reader = Callable[[AsyncSession, CurrentUser, Sequence[Any]], Awaitable[list[dict[str, Any]]]]


@dataclass
class Resource:
    path: str  # URL segment
    model: Any
    module: str  # permission key
    label: str
    fields: tuple[str, ...]  # columns returned to readers and compared for the audit trail
    api: str  # SRS API id prefix, for the OpenAPI description
    search: tuple[Any, ...] = ()
    filters: dict[str, Any] = field(default_factory=dict)  # column, or function(raw value) -> condition
    sorts: tuple[str, ...] = ()
    default_sort: str = "-created_at"
    versioned: bool = True
    create: Optional[type[Body]] = None
    update: Optional[type[Versioned]] = None
    scope: Optional[Callable[[Select[Any], CurrentUser], Select[Any]]] = None
    list_scope: Optional[Callable[[Select[Any], CurrentUser], Select[Any]]] = None  # extra default filter for lists
    enrich: Optional[Reader] = None  # extra keys per row, such as related names
    detail: Optional[Callable[[AsyncSession, CurrentUser, Any, dict[str, Any]], Awaitable[None]]] = None
    before_create: Optional[Callable[[AsyncSession, CurrentUser, dict[str, Any]], Awaitable[None]]] = None
    before_update: Optional[Callable[[AsyncSession, CurrentUser, Any, dict[str, Any]], Awaitable[None]]] = None
    after_update: Optional[Callable[[AsyncSession, CurrentUser, Any, dict[str, Any]], Awaitable[None]]] = None
    duplicate: tuple[str, str] = ("DUPLICATE_RECORD", "A record with these values already exists")

    @property
    def object_type(self) -> str:
        return str(self.model.__tablename__)

    async def fetch(self, db: AsyncSession, user: CurrentUser, id_: uuid.UUID, lock: bool = False) -> Any:
        """Missing and out-of-scope rows are indistinguishable to the caller."""
        stmt = select(self.model).where(self.model.id == id_)
        if self.scope:
            stmt = self.scope(stmt, user)
        if lock:
            stmt = stmt.with_for_update(of=self.model).execution_options(populate_existing=True)
        row = (await db.execute(stmt)).scalar_one_or_none()
        if row is None:
            raise not_found(self.label)
        return row

    async def read(self, db: AsyncSession, user: CurrentUser, rows: Sequence[Any]) -> list[dict[str, Any]]:
        base = STAMPS if self.versioned else ("id", "created_at")
        out = [dump(r, *base, *self.fields) for r in rows]
        if self.enrich and rows:
            for target, extra in zip(out, await self.enrich(db, user, rows)):
                target.update(extra)
        return out

    async def read_one(self, db: AsyncSession, user: CurrentUser, row: Any) -> dict[str, Any]:
        data = (await self.read(db, user, [row]))[0]
        if self.detail:
            await self.detail(db, user, row, data)
        return data


async def commit(db: AsyncSession, duplicate: tuple[str, str] = ("DUPLICATE_RECORD", "A record with these values already exists")) -> None:
    try:
        await db.commit()
    except (IntegrityError, StaleDataError) as exc:
        await db.rollback()
        raise translate(exc, duplicate)


async def flush(db: AsyncSession) -> None:
    try:
        await db.flush()
    except (IntegrityError, StaleDataError):
        raise conflict("STALE_VERSION", "This record was changed by someone else. Reload it and review before saving.")


def translate(exc: Exception, duplicate: tuple[str, str]) -> Exception:
    if isinstance(exc, StaleDataError):
        return conflict("STALE_VERSION", "This record was changed by someone else. Reload it and review before saving.")
    text = str(getattr(exc, "orig", exc)).lower()
    return conflict(*duplicate) if "unique" in text else exc


def expect_version(row: Any, row_version: Optional[int], if_match: Optional[str]) -> None:
    """SRS 15.1: the caller states the version it edited, by If-Match header or row_version field."""
    given = row_version
    if if_match is not None:
        try:
            given = int(if_match.strip().removeprefix("W/").strip('"'))
        except ValueError:
            raise field_error("If-Match", "Send the row_version of the record you edited")
    if given is None:
        raise field_error("row_version", "Send the row_version of the record you edited", "VERSION_REQUIRED")
    if given != row.row_version:
        raise stale_version(row.row_version)


def _filter_value(column: Any, name: str, raw: str) -> Any:
    try:
        if isinstance(column.type, Uuid):
            return uuid.UUID(raw)
        if isinstance(column.type, Boolean):
            return {"true": True, "false": False}[raw.lower()]
        if column.type.python_type is int:
            return int(raw)
    except (ValueError, KeyError):
        raise field_error("filter", f"'{raw}' is not a valid value for {name}")
    return raw


def like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


async def count_some(db: AsyncSession, stmt: Select[Any]) -> tuple[int, bool]:
    """Counting stops early: an exact number over hundreds of thousands of rows costs more than showing a page (NFR-07)."""
    found = (await db.execute(select(func.count()).select_from(stmt.limit(MAX_COUNTED + 1).subquery()))).scalar_one()
    return min(found, MAX_COUNTED), found > MAX_COUNTED


def linked(column: Any, keys: Select[Any], label: Any) -> Callable[[str], Any]:
    """Searches a linked record by name: finds the names first, so their index is used, then the rows that point to them."""
    return lambda pattern: column.in_(keys.where(label.ilike(pattern, escape="\\")))


def list_query(res: Resource, stmt: Select[Any], q: Optional[str], filters: list[str], sort: Optional[str]) -> Select[Any]:
    if q and q.strip() and res.search:
        stmt = stmt.where(or_(*(c(like(q.strip())) if inspect.isfunction(c) else c.ilike(like(q.strip()), escape="\\") for c in res.search)))
    for item in filters:
        name, sep, raw = item.partition(":")
        if not sep or name not in res.filters:
            raise field_error("filter", f"Use field:value with one of: {', '.join(res.filters) or 'none'}")
        column = res.filters[name]
        stmt = stmt.where(column(raw) if inspect.isfunction(column) else column == _filter_value(column, name, raw))
    key = sort or res.default_sort
    name = key.lstrip("-")
    if name not in (*res.sorts, "created_at", *(("updated_at",) if res.versioned else ())):
        raise field_error("sort", f"Cannot sort by '{name}'")
    column = getattr(res.model, name)
    return stmt.order_by(column.desc() if key.startswith("-") else column.asc(), res.model.id)


async def history(db: AsyncSession, object_type: str, id_: uuid.UUID) -> list[dict[str, Any]]:
    from app.services.lookup import user_names

    stmt = select(AuditEvent).where(AuditEvent.object_ref == f"{object_type}:{id_}").order_by(AuditEvent.seq.desc()).limit(200)
    events = (await db.execute(stmt)).scalars().all()
    names = await user_names(db, {e.actor_id for e in events})
    return [
        {**dump(e, "id", "action", "reason", "created_at", "correlation_id"), "actor_name": names.get(e.actor_id, "System"), "before": e.before, "after": e.after}
        for e in events
    ]


def build_router(res: Resource, router: Optional[APIRouter] = None) -> APIRouter:
    """Add the standard endpoints. Pass a router that already holds fixed paths such as /export."""
    router = router or APIRouter(prefix=f"/{res.path}", tags=[res.label], route_class=IdempotentRoute)
    view = require_permission(res.module, "view")

    @router.get("", summary=f"List {res.path} ({res.api})", response_model=None)
    async def list_rows(
        q: Annotated[Optional[str], Query(max_length=255)] = None,
        filter: Annotated[list[str], Query(description="field:value, repeatable")] = [],  # noqa: A002, B006
        sort: Optional[str] = None,
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 50,
        user: CurrentUser = Depends(view),
        db: AsyncSession = Depends(get_db),
    ) -> ReadyJSON:
        stmt = select(res.model)
        for narrow in (res.scope, res.list_scope):
            if narrow:
                stmt = narrow(stmt, user)
        stmt = list_query(res, stmt, q, filter, sort)
        if page * page_size > MAX_COUNTED + 100:
            raise field_error("page", "Use the search or a filter to reach older records", "TOO_FAR")
        total, more = await count_some(db, stmt.order_by(None).with_only_columns(res.model.id))
        # Sorted by id alone, which an index can answer; only the rows on the page are then read in full.
        ids = (await db.execute(stmt.with_only_columns(res.model.id).offset((page - 1) * page_size).limit(page_size))).scalars().all()
        found = {r.id: r for r in (await db.execute(select(res.model).where(res.model.id.in_(ids)))).scalars()} if ids else {}
        rows = [found[i] for i in ids if i in found]
        return ReadyJSON(ok(await res.read(db, user, rows), page=page, page_size=page_size, total=total, more=int(more)))

    if res.create:

        @router.post("", status_code=201, summary=f"Create {res.path} ({res.api})", response_model=None)
        async def create_row(
            payload: res.create,  # type: ignore[name-defined]
            user: CurrentUser = Depends(require_permission(res.module, "create")),
            db: AsyncSession = Depends(get_db),
        ) -> dict[str, Any]:
            values = payload.model_dump()
            if res.before_create:
                await res.before_create(db, user, values)
            row = res.model(**values)
            db.add(row)
            try:
                await db.flush()
            except IntegrityError as exc:
                raise translate(exc, res.duplicate)
            await audit.record(db, user, "create", res.object_type, row.id, after=dump(row, *res.fields))
            await commit(db, res.duplicate)
            return ok(await res.read_one(db, user, row))

    @router.get("/{id}", summary=f"Get one of {res.path} ({res.api})", response_model=None)
    async def get_row(id: uuid.UUID, user: CurrentUser = Depends(view), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:  # noqa: A002
        return ok(await res.read_one(db, user, await res.fetch(db, user, id)))

    if res.update:

        @router.patch("/{id}", summary=f"Update {res.path} ({res.api})", response_model=None)
        async def update_row(
            id: uuid.UUID,  # noqa: A002
            payload: res.update,  # type: ignore[name-defined]
            if_match: Annotated[Optional[str], Header()] = None,
            user: CurrentUser = Depends(require_permission(res.module, "update")),
            db: AsyncSession = Depends(get_db),
        ) -> dict[str, Any]:
            row = await res.fetch(db, user, id, lock=True)
            expect_version(row, payload.row_version, if_match)
            changes = payload.model_dump(exclude_unset=True, exclude={"row_version"})
            for name, value in changes.items():
                if value is None and not type(payload).model_fields[name].is_required() and name not in NULLABLE:
                    raise field_error(name, "This field cannot be empty")
            before = dump(row, *res.fields)
            if res.before_update:
                await res.before_update(db, user, row, changes)
            for name, value in changes.items():
                setattr(row, name, value)
            after = dump(row, *res.fields)
            changed = [f for f in res.fields if before[f] != after[f]]
            if db.is_modified(row):
                try:
                    await db.flush()
                except (IntegrityError, StaleDataError) as exc:
                    raise translate(exc, res.duplicate)
                if res.after_update:
                    await res.after_update(db, user, row, changes)
                await audit.record(
                    db, user, "update", res.object_type, row.id, {f: before[f] for f in changed}, {f: after[f] for f in changed}
                )
                await commit(db, res.duplicate)
            return ok(await res.read_one(db, user, row))

    if res.versioned:

        @router.get("/{id}/history", summary=f"Change history of {res.path} ({res.api})", response_model=None)
        async def get_history(id: uuid.UUID, user: CurrentUser = Depends(view), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:  # noqa: A002
            row = await res.fetch(db, user, id)
            return ok(await history(db, res.object_type, row.id))

    return router


# Update fields a client may set back to null.
NULLABLE = {"notes", "endpoint_url", "expected"}
