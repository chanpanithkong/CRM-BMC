"""Runs on a throwaway SQLite file, or on PostgreSQL when both variables are set (see README):

TEST_DATABASE_URL        the application role, restricted by row-level security
TEST_OWNER_DATABASE_URL  the migration role; provisions the test workspaces
"""
import hashlib
import os
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

_tmp = Path(tempfile.mkdtemp(prefix="crm-test-"))
os.environ.update(
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{(_tmp / 'test.db').as_posix()}",
    ENVIRONMENT="test", SEED_DEMO_DATA="false", UPLOAD_DIR=str(_tmp / "uploads"), MINIO_ENDPOINT="",
    MAX_SESSIONS_PER_USER="0", USER_RATE_PER_MINUTE="100000",  # tested on their own
)

import pytest_asyncio  # noqa: E402
from argon2 import PasswordHasher  # noqa: E402
from httpx import ASGITransport, AsyncClient, Response  # noqa: E402
from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402

from app.core import rbac, ratelimit  # noqa: E402
from app.core.database import AsyncSessionLocal, Base, ScopedSession, engine  # noqa: E402
from app.core import security  # noqa: E402
from app.core.security import generate_totp_code  # noqa: E402
from app.core.tenancy import set_tenant  # noqa: E402
from app.main import app  # noqa: E402
from app.models.access import Tenant  # noqa: E402
from app.services.seed import SEED_USERS, SLUG, seed_demo  # noqa: E402
from app.services.tenants import provision  # noqa: E402

# Real hashing costs 64 MiB and tenths of a second per sign-in; test_foundation checks the real parameters.
PRODUCTION_HASHER = security._ph
security._ph = PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1)
security._DUMMY_HASH = security._ph.hash("no such account")

API = "/api/v1"
OTHER = "mekong"
OTHER_ADMIN = ("admin@mekong.test", "Mekong@2026!")
PASSWORDS = {login: password for login, password, *_ in SEED_USERS}
IS_POSTGRES = engine.dialect.name == "postgresql"
owner_engine = create_async_engine(os.environ["TEST_OWNER_DATABASE_URL"]) if IS_POSTGRES else engine
OwnerSession = async_sessionmaker(owner_engine, class_=AsyncSession, sync_session_class=ScopedSession, expire_on_commit=False, autoflush=False)


class Caller:
    """HTTP client signed in as one user."""

    def __init__(self, http: AsyncClient, body: dict, workspace: str, email: str, password: str, secret: str | None):
        self.http, self.token, self.user_id = http, body["access_token"], body["user_id"]
        self.workspace, self.email, self.password, self.secret = workspace, email, password, secret

    async def send(self, method: str, path: str, **kw) -> Response:
        headers = {"Authorization": f"Bearer {self.token}", **kw.pop("headers", {})}
        return await self.http.request(method, API + path, headers=headers, **kw)

    async def get(self, path: str, **kw) -> Response:
        return await self.send("GET", path, **kw)

    async def post(self, path: str, json: dict | None = None, **kw) -> Response:
        return await self.send("POST", path, json=json, **kw)

    async def patch(self, path: str, json: dict, **kw) -> Response:
        return await self.send("PATCH", path, json=json, **kw)

    async def data(self, path: str, **kw):
        r = await self.get(path, **kw)
        assert r.status_code == 200, r.text
        return r.json()["data"]

    async def make(self, path: str, status: int = 201, **json):
        r = await self.post(path, json)
        assert r.status_code == status, r.text
        return r.json()["data"]


async def refresh(http: AsyncClient, user_id: str, **headers: str) -> Response:
    """What the browser does: send the readable cookie back as a header."""
    return await http.post(f"{API}/users/{user_id}/refresh", headers={"X-CSRF-Token": http.cookies.get("crm_csrf", ""), **headers})


def new_http() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def raw_login(http: AsyncClient, email: str, password: str, workspace: str = SLUG, **extra) -> Response:
    return await http.post(f"{API}/tenants/login", json={"workspace": workspace, "login_email": email, "password": password, **extra})


async def sign_in(email: str, password: str, workspace: str = SLUG) -> Caller:
    """Password sign-in, enrolling an authenticator when the role demands one."""
    http, secret = new_http(), None
    r = await raw_login(http, email, password, workspace)
    assert r.status_code == 200, r.text
    body = r.json()["data"]
    if "enrollment_token" in body:
        token = body["enrollment_token"]
        secret = (await http.post(f"{API}/auth/mfa/enroll", json={"enrollment_token": token})).json()["data"]["secret"]
        r = await http.post(f"{API}/auth/mfa/confirm", json={"enrollment_token": token, "code": generate_totp_code(secret)})
        assert r.status_code == 200, r.text
        body = r.json()["data"]
    return Caller(http, body, workspace, email, password, secret)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def cleanup():
    yield
    await engine.dispose()
    await owner_engine.dispose()
    shutil.rmtree(_tmp, ignore_errors=True)


@pytest_asyncio.fixture(scope="module", autouse=True)
async def database(cleanup):
    """Every test file starts from the demo data alone. PostgreSQL is migrated by Alembic before the run: one database per file."""
    if not IS_POSTGRES:
        await engine.dispose()
        for name in ("test.db", "test.db-wal", "test.db-shm"):
            (_tmp / name).unlink(missing_ok=True)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    async with OwnerSession() as db:
        await seed_demo(db)
    async with OwnerSession() as db:
        await provision(db, OTHER, "Mekong Trading", "BB", "Battambang", OTHER_ADMIN[0], "Other Admin", OTHER_ADMIN[1], must_change=False)


@pytest_asyncio.fixture(autouse=True)
async def fresh_limits():
    ratelimit.reset()


@pytest_asyncio.fixture(scope="module")
async def people(database):
    """One signed-in caller per demo role, plus the Siem Reap seller and the other workspace's administrator."""
    names = {"admin": "admin", "steward": "steward", "seller": "seller", "manager": "manager", "marketer": "marketer",
             "agent": "agent", "auditor": "auditor", "analyst": "analyst", "seller_sr": "seller.sr"}
    out = {k: await sign_in(f"{v}@tonle.test", PASSWORDS[f"{v}@tonle.test"]) for k, v in names.items()}
    ratelimit.reset()
    out["outsider"] = await sign_in(*OTHER_ADMIN, workspace=OTHER)
    return SimpleNamespace(**out)


@pytest_asyncio.fixture
async def http():
    async with new_http() as c:
        yield c


async def tenant_session(db: AsyncSession, slug: str = SLUG) -> AsyncSession:
    await set_tenant(db, (await db.execute(select(Tenant.id).where(Tenant.slug == slug))).scalar_one())
    return db


@pytest_asyncio.fixture
async def db():
    """Session scoped to the demo workspace, connected as the application role."""
    async with AsyncSessionLocal() as s:
        yield await tenant_session(s)


async def count(db: AsyncSession, model, *where) -> int:
    return (await db.execute(select(func.count(model.id)).where(*where))).scalar_one()


async def new_member(people, email: str, role: str = rbac.SELLER, branch: str = "PP", password: str = "Welcome2026") -> tuple[dict, dict]:
    user = await people.admin.make("/users", login_email=email, active=True, full_name=email.split("@")[0].title(), password=password)
    branch_id = next(b["id"] for b in await people.admin.data("/branches") if b["branch_code"] == branch)
    return user, await people.admin.make("/memberships", user_id=user["id"], branch_id=branch_id, role=role)


async def upload(caller: Caller, text: str, name: str = "contacts.csv") -> dict:
    r = await caller.send("POST", "/files", files={"file": (name, text.encode("utf-8"), "text/csv")})
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["digest"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    return data


def code(r: Response) -> str:
    return r.json()["error"]["code"]
