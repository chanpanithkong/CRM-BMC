"""Copies one workspace into a database of its own (NFR-18). The operator stops the application first; see the runbook."""
import uuid
from typing import Any

from sqlalchemy import Table, Text, bindparam, func, select, text, type_coerce
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core.crypto import EncryptedString
from app.core.database import Base
from app.models.access import Tenant

BATCH = 500


class RelocationError(RuntimeError):
    pass


def _mine(table: Table, tenant_id: uuid.UUID) -> Any:
    return table.c.id == tenant_id if table.name == Tenant.__tablename__ else table.c.tenant_id == tenant_id


async def _see(conn: AsyncConnection, tenant_id: uuid.UUID) -> None:
    """Row-level security binds the owner of the tables too."""
    if conn.dialect.name == "postgresql":
        await conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)})


async def _copy(source: AsyncConnection, target: AsyncConnection, table: Table, tenant_id: uuid.UUID) -> int:
    # Encrypted values travel as they are: they are neither opened nor written anew.
    columns = [type_coerce(c, Text).label(c.name) if isinstance(c.type, EncryptedString) else c for c in table.c]
    insert = table.insert().values({c.name: type_coerce(bindparam(c.name), Text) for c in table.c if isinstance(c.type, EncryptedString)})
    own_key = [f.parent for f in table.foreign_keys if f.column.table is table]
    later: list[tuple[Any, dict[str, Any]]] = []
    done, last = 0, None
    while True:
        stmt = select(*columns).where(_mine(table, tenant_id)).order_by(table.c.id).limit(BATCH)
        rows = [dict(r) for r in (await source.execute(stmt.where(table.c.id > last) if last else stmt)).mappings()]
        if not rows:
            break
        last = rows[-1]["id"]
        for column in own_key:  # a row may point at one that comes later
            for r in rows:
                if r[column.name] is not None:
                    later.append((r["id"], {column.name: r[column.name]}))
                    r[column.name] = None
        await target.execute(insert, rows)
        done += len(rows)
    for id_, values in later:
        await target.execute(table.update().where(table.c.id == id_).values(values))
    return done


async def _count(conn: AsyncConnection, table: Table, tenant_id: uuid.UUID) -> int:
    return (await conn.execute(select(func.count()).select_from(table).where(_mine(table, tenant_id)))).scalar_one()


async def copy_workspace(source: AsyncEngine, target: AsyncEngine, slug: str) -> tuple[uuid.UUID, int]:
    """All of it or nothing. The rows stay in the shared database too, until the operator removes them."""
    tenants, total = Base.metadata.tables[Tenant.__tablename__], 0
    try:
        async with source.connect() as old, target.begin() as new:
            if old.dialect.name == "postgresql":
                await old.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
            tenant_id = (await old.execute(select(tenants.c.id).where(tenants.c.slug == slug.strip().lower()))).scalar_one_or_none()
            if tenant_id is None:
                raise RelocationError(f"No workspace is called '{slug}'")
            for conn in (old, new):
                await _see(conn, tenant_id)
            if await _count(new, tenants, tenant_id):
                raise RelocationError("The target database already holds this workspace")
            for table in Base.metadata.sorted_tables:
                copied = await _copy(old, new, table, tenant_id)
                if not copied == await _count(old, table, tenant_id) == await _count(new, table, tenant_id):
                    raise RelocationError(f"{table.name} differs after the copy. Nothing was kept.")
                total += copied
    finally:
        await source.dispose()
        await target.dispose()
    return tenant_id, total
