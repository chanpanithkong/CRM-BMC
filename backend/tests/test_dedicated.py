"""NFR-18: a large workspace moves to a database of its own by configuration."""
import asyncio
import os
import subprocess
import sys

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core import database
from app.core.config import Settings
from app.core.database import AsyncSessionLocal, Base
from app.models.access import User
from app.models.accounts import Account
from app.models.integration import Connector
from app.services import audit, housekeeping, jobs, relocate, worker
from tests.conftest import IS_POSTGRES, OTHER, _tmp, engine, owner_engine, sign_in, tenant_session
from tests.test_accounts import merge, new_contact


def copy_of(source):
    """relocate() closes the engines it is given."""
    return create_async_engine(source.url)


async def second_database():
    """An empty database with the schema: (owner, application) engines."""
    if not IS_POSTGRES:
        made = database.connect(f"sqlite+aiosqlite:///{(_tmp / 'own.db').as_posix()}")
        async with made.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        return made, made
    name = f"{owner_engine.url.database}_own"
    async with owner_engine.connect() as conn:
        await conn.execution_options(isolation_level="AUTOCOMMIT")
        await conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await conn.execute(text(f'CREATE DATABASE "{name}"'))
    owner, app = (e.url.set(database=name) for e in (owner_engine, engine))
    env = {**os.environ, "MIGRATION_DATABASE_URL": owner.render_as_string(hide_password=False)}
    await asyncio.to_thread(subprocess.run, [sys.executable, "-m", "alembic", "upgrade", "head"], env=env, check=True, capture_output=True)
    return create_async_engine(owner), create_async_engine(app)


async def rows(where, model, tenant_id):
    """Counted as the owner, past the router and the filters."""
    async with where.connect() as conn:
        if IS_POSTGRES:
            await conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)})
        return (await conn.execute(select(func.count()).select_from(model.__table__).where(model.__table__.c.tenant_id == tenant_id))).scalar_one()


async def test_a_workspace_moves_and_everything_goes_on(people, db, monkeypatch):
    outsider = people.outsider
    seller = await outsider.make("/users", login_email="seller@mekong.test", active=True, full_name="Mekong Seller", password="Welcome2026")
    steward = await outsider.make("/users", login_email="steward@mekong.test", active=True, full_name="Mekong Steward", password="Welcome2026")
    branch = (await outsider.data("/branches"))[0]["id"]
    for user, role in ((seller, "SALES_REPRESENTATIVE"), (steward, "DATA_STEWARD")):
        await outsider.make("/memberships", user_id=user["id"], branch_id=branch, role=role)
    async with AsyncSessionLocal() as s:  # no temporary-password step in this test
        await tenant_session(s, OTHER)
        await s.execute(update(User).values(must_change_password=False), execution_options={"synchronize_session": False})
        await s.commit()
    keeper = await sign_in("steward@mekong.test", "Welcome2026", OTHER)
    account = await keeper.make("/accounts", legal_name="Moved Ltd", owner_id=seller["id"], province="Battambang")

    class Two:
        steward = keeper
    first, second = await new_contact(Two, account, "First Person", "first@moved.test"), await new_contact(Two, account, "Second Person")
    assert (await merge(Two, account, first, second)).status_code == 200  # one contact points at another
    await outsider.make("/connectors", provider="Secret keeper", secret_ref="vault://moved")

    owner, own = await second_database()
    tenant_id, copied = await relocate.copy_workspace(copy_of(owner_engine), copy_of(owner), OTHER)
    assert copied > 30 and await rows(owner, Account, tenant_id) == 1
    with pytest.raises(relocate.RelocationError):
        await relocate.copy_workspace(copy_of(owner_engine), copy_of(owner), OTHER)
    with pytest.raises(relocate.RelocationError):
        await relocate.copy_workspace(copy_of(owner_engine), copy_of(owner), "nobody")

    monkeypatch.setitem(database.dedicated, tenant_id, own)
    shared = await rows(owner_engine, Account, tenant_id)
    # The same sessions, sign-in, names and secrets work; what is new lands in the own database only.
    assert (await keeper.data(f"/accounts/{account['id']}"))["legal_name"] == "Moved Ltd"
    again = await sign_in("steward@mekong.test", "Welcome2026", OTHER)
    await again.make("/accounts", legal_name="New Home Ltd", owner_id=seller["id"], province="Kep")
    assert await rows(owner, Account, tenant_id) == 2 and await rows(owner_engine, Account, tenant_id) == shared
    async with AsyncSessionLocal() as s:
        await tenant_session(s, OTHER)
        assert await audit.verify_chain(s) is None
        assert (await s.execute(select(Connector.secret_ref).where(Connector.provider == "Secret keeper"))).scalar_one() == "vault://moved"
    # The other workspace neither moved nor sees any of it.
    names = [a["legal_name"] for a in await people.steward.data("/accounts?page_size=100")]
    assert names and not {"Moved Ltd", "New Home Ltd"} & set(names)
    assert (await people.steward.get(f"/accounts/{account['id']}")).status_code == 404
    assert (await people.admin.data("/tenants"))[0]["slug"] == "tonle"

    # Background work reaches both. When the own database is down, the shared one is still served.
    await housekeeping.run_daily_jobs()
    await worker.run_frequent_jobs()
    assert await rows(owner, housekeeping.BackgroundJobRun, tenant_id) >= len(housekeeping.JOBS)
    broken = make_url("sqlite+aiosqlite:////no/such/folder/x.db") if not IS_POSTGRES else own.url.set(port=1)
    monkeypatch.setitem(database.dedicated, tenant_id, create_async_engine(broken))
    assert await jobs.reachable(tenant_id) is False
    await worker.run_frequent_jobs()
    assert (await people.steward.get("/accounts")).status_code == 200
    await own.dispose()
    await owner.dispose()


def test_the_setting_is_read_from_the_environment(monkeypatch):
    id_ = "7a4c1f0e-1111-4222-8333-444455556666"
    monkeypatch.setenv("TENANT_DATABASES", f'{{"{id_}": "postgresql+asyncpg://x/y"}}')
    assert {str(k): v for k, v in Settings().tenant_databases.items()} == {id_: "postgresql+asyncpg://x/y"}
    monkeypatch.setenv("TENANT_DATABASES", "")
    assert Settings().tenant_databases == {}
