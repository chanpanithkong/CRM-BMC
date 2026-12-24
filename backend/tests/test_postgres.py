"""Database-level isolation, checked with raw SQL as the application role. Runs only against PostgreSQL."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.database import Base, engine
from app.models.base import LedgerMixin
from app.services.security_alerts import is_crossing
from tests.conftest import IS_POSTGRES, SLUG, owner_engine

pytestmark = pytest.mark.skipif(not IS_POSTGRES, reason="needs TEST_DATABASE_URL")
LEDGERS = [m.class_.__tablename__ for m in Base.registry.mappers if issubclass(m.class_, LedgerMixin)]


async def rows(conn, sql, **kw):
    return (await conn.execute(text(sql), kw)).all()


async def enter(conn, slug):
    tid = (await rows(conn, "SELECT id FROM tenants WHERE slug = :s", s=slug))[0][0]
    await conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tid)})
    return tid


async def test_role_cannot_skip_row_security():
    async with engine.connect() as c:
        assert await rows(c, "SELECT rolsuper, rolbypassrls, rolcreaterole FROM pg_roles WHERE rolname = current_user") == [(False, False, False)]


async def test_every_tenant_table_is_protected():
    async with engine.connect() as c:
        found = {r[0] for r in await rows(c, """
            SELECT c.relname FROM pg_class c JOIN pg_policy p ON p.polrelid = c.oid
            WHERE c.relrowsecurity AND c.relforcerowsecurity AND p.polwithcheck IS NOT NULL""")}
    assert found == set(Base.metadata.tables) - {"tenants"}


async def test_raw_sql_sees_one_tenant_or_nothing():
    async with engine.connect() as c:
        for table in Base.metadata.tables:
            if table != "tenants":
                assert await rows(c, f"SELECT 1 FROM {table} LIMIT 1") == [], table
        tid = await enter(c, SLUG)
        assert await rows(c, "SELECT DISTINCT tenant_id FROM users") == [(tid,)]
        assert (await c.execute(text("UPDATE branches SET city = city WHERE tenant_id <> :t"), {"t": tid})).rowcount == 0


async def test_row_for_another_tenant_is_refused():
    async with engine.connect() as c:
        other = await enter(c, "mekong")
        await enter(c, SLUG)
        with pytest.raises(DBAPIError, match="row-level security") as stopped:
            await c.execute(text("INSERT INTO audit_heads (id, tenant_id, seq, last_hash) VALUES (gen_random_uuid(), :t, 0, '')"), {"t": other})
        assert is_crossing(stopped.value)


async def test_setting_does_not_outlive_its_transaction():
    async with engine.connect() as c:
        await enter(c, SLUG)
        await c.commit()
        assert await rows(c, "SELECT 1 FROM users LIMIT 1") == []


@pytest.mark.parametrize("table", LEDGERS)
async def test_ledgers_refuse_changes_even_from_the_owner(people, table):
    for sql in (f"UPDATE {table} SET created_at = now()", f"DELETE FROM {table}", f"TRUNCATE {table} CASCADE"):
        async with engine.connect() as c:
            await enter(c, SLUG)
            with pytest.raises(DBAPIError, match="permission denied"):
                await c.execute(text(sql))
    async with owner_engine.connect() as c:
        with pytest.raises(DBAPIError, match="append-only"):
            await c.execute(text(f"TRUNCATE {table} CASCADE"))
        await c.rollback()
        if table == "access_events":  # sign-ins filled this one; a row trigger needs a row
            with pytest.raises(DBAPIError, match="append-only"):
                await c.execute(text("UPDATE access_events SET outcome = 'forged'"))


async def test_api_cannot_create_workspaces_or_delete_business_records():
    for sql in ("INSERT INTO tenants (id) VALUES (gen_random_uuid())", "DELETE FROM contacts", "DELETE FROM users"):
        async with engine.connect() as c:
            with pytest.raises(DBAPIError, match="permission denied"):
                await c.execute(text(sql))
