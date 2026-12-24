"""Recovery codes, alerts, limits, scanning, storage, background failures and metrics."""
import asyncio
import json
import logging
import os
import uuid
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import create_async_engine

from app.cli import reencrypt
from app.core import crypto, ratelimit
from app.core.config import get_settings
from app.core.database import engine
from app.core.exceptions import AppException
from app.core.logs import JsonFormatter
from app.core.security import generate_totp_code
from app.models.access import RecoveryCode, User
from app.models.base import utc_now
from app.models.integration import StoredFile
from app.models.platform import BackgroundJobRun, JobFailure, Notification
from app.services import housekeeping, storage_service, worker
from app.services.numbering import local_today
from tests.conftest import API, Caller, code, count, new_http, new_member, raw_login, refresh, sign_in, upload

STATE = {"synchronize_session": False}


async def titles(caller):
    return [n["title"] for n in (await caller.data("/notifications"))["items"]]


# ------------------------------------------------------------------ recovery codes (SEC-02)
async def test_recovery_codes_work_once(people, db):
    await new_member(people, "codes@tonle.test", role="AUDIT_REVIEWER")
    async with new_http() as http:
        token = (await raw_login(http, "codes@tonle.test", "Welcome2026")).json()["data"]["enrollment_token"]
        secret = (await http.post(f"{API}/auth/mfa/enroll", json={"enrollment_token": token})).json()["data"]["secret"]
        body = (await http.post(f"{API}/auth/mfa/confirm", json={"enrollment_token": token, "code": generate_totp_code(secret)})).json()["data"]
        codes = body["recovery_codes"]
        assert len(set(codes)) == 10 and all(len(c) == 19 for c in codes)
        stored = (await db.execute(text("SELECT code_hash FROM recovery_codes"))).scalars().all()
        assert not set(codes) & set(stored)
        assert (await raw_login(http, "codes@tonle.test", "Welcome2026")).json()["data"] == {"mfa_required": True}
        ok = await raw_login(http, "codes@tonle.test", "Welcome2026", recovery_code=codes[0].lower().replace("-", " "))
        assert ok.status_code == 200, ok.text
        caller = Caller(http, ok.json()["data"], "tonle", "codes@tonle.test", "Welcome2026", secret)
        assert (await caller.data("/auth/me"))["recovery_codes_left"] == 9
        assert "A recovery code was used to sign in" in await titles(caller)
        again = await raw_login(http, "codes@tonle.test", "Welcome2026", recovery_code=codes[0])
        assert again.status_code == 401 and code(again) == "INVALID_MFA"
        assert (await raw_login(http, "codes@tonle.test", "Wrong2026xx", recovery_code=codes[1])).status_code == 401
        # new codes need a current authenticator code, and end the old ones
        assert code(await caller.post("/auth/recovery-codes", {"code": "000000"})) == "INVALID_MFA"
        await db.execute(update(User).where(User.login_email == "codes@tonle.test").values(mfa_last_step=None), execution_options=STATE)
        await db.commit()
        fresh = await caller.make("/auth/recovery-codes", 200, code=generate_totp_code(secret))
        assert (await raw_login(http, "codes@tonle.test", "Welcome2026", recovery_code=codes[1])).status_code == 401
        assert (await raw_login(http, "codes@tonle.test", "Welcome2026", recovery_code=fresh["recovery_codes"][0])).status_code == 200
    user = next(u for u in await people.admin.data("/users?q=codes@") if u["login_email"] == "codes@tonle.test")
    await people.admin.make(f"/users/{user['id']}/reset-mfa", 200, reason="Lost phone, checked by video", row_version=user["row_version"])
    assert await count(db, RecoveryCode, RecoveryCode.user_id == uuid.UUID(user["id"])) == 0
    assert "Authenticator reset" in await titles(people.admin)


# ------------------------------------------------------------------ alerts (SEC-24)
async def test_administrators_hear_about_lockouts_roles_and_large_exports(people, http, monkeypatch):
    user, membership = await new_member(people, "watched@tonle.test")
    assert "Role given or changed" in await titles(people.admin)
    changed = await people.admin.patch(f"/memberships/{membership['id']}", {"role": "SUPPORT_AGENT", "row_version": membership["row_version"]})
    assert changed.status_code == 200
    items = (await people.admin.data("/notifications"))["items"]
    assert any("SALES_REPRESENTATIVE → SUPPORT_AGENT" in n["message"] and n["severity"] == "WARNING" for n in items)
    for _ in range(5):
        await raw_login(http, "watched@tonle.test", "Wrong2026xx")
    assert "Account locked after wrong sign-ins" in await titles(people.admin)
    assert "Account locked after wrong sign-ins" not in await titles(people.seller)
    await people.manager.get("/contacts/export")
    assert "Large export" not in await titles(people.admin)
    monkeypatch.setattr(get_settings(), "EXPORT_ALERT_ROWS", 1)
    assert (await people.manager.get("/contacts/export")).status_code == 200
    assert "Large export" in await titles(people.admin)


# ------------------------------------------------------------------ sessions and limits (SEC-04, SEC-19)
async def test_one_more_sign_in_ends_the_oldest_session(people, monkeypatch):
    await new_member(people, "many@tonle.test")
    monkeypatch.setattr(get_settings(), "MAX_SESSIONS_PER_USER", 2)
    sessions = [await sign_in("many@tonle.test", "Welcome2026") for _ in range(3)]
    assert [(await s.get("/auth/me")).status_code for s in sessions] == [401, 200, 200]
    assert (await refresh(sessions[0].http, sessions[0].user_id)).status_code == 401


async def test_each_user_has_a_general_limit(people, monkeypatch):
    monkeypatch.setattr(get_settings(), "USER_RATE_PER_MINUTE", 3)
    rs = [await people.seller.get("/auth/me") for _ in range(4)]
    assert [r.status_code for r in rs] == [200, 200, 200, 429] and int(rs[-1].headers["Retry-After"]) > 0
    assert (await people.agent.get("/auth/me")).status_code == 200


async def test_a_lost_redis_does_not_stop_the_service(monkeypatch):
    monkeypatch.setattr(get_settings(), "REDIS_URL", "redis://127.0.0.1:1/0")
    monkeypatch.setattr(ratelimit, "_redis", None)
    bucket = uuid.uuid4().hex
    await ratelimit.check(bucket, 1)
    with pytest.raises(AppException):
        await ratelimit.check(bucket, 1)


@pytest.mark.skipif(not os.environ.get("TEST_REDIS_URL"), reason="needs TEST_REDIS_URL")
async def test_redis_counts_for_every_process(monkeypatch):
    monkeypatch.setattr(get_settings(), "REDIS_URL", os.environ.get("TEST_REDIS_URL"))
    monkeypatch.setattr(ratelimit, "_redis", None)
    bucket = uuid.uuid4().hex
    results = await asyncio.gather(*(ratelimit.check(bucket, 5, 1) for _ in range(20)), return_exceptions=True)
    assert sum(r is None for r in results) == 5
    ratelimit.reset()  # this process forgets, Redis does not
    with pytest.raises(AppException) as e:
        await ratelimit.check(bucket, 5, 1)
    assert int(e.value.headers["Retry-After"]) == 1
    await asyncio.sleep(1.1)
    await ratelimit.check(bucket, 5, 1)


# ------------------------------------------------------------------ uploads (SEC-22)
class Clamd:
    """Speaks the INSTREAM protocol of the real scanner."""

    async def __aenter__(self):
        self.got = b""
        self.server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_):
        self.server.close()

    async def _serve(self, reader, writer):
        assert await reader.readexactly(10) == b"zINSTREAM\0"
        self.got = b""
        while size := int.from_bytes(await reader.readexactly(4), "big"):
            self.got += await reader.readexactly(size)
        writer.write(b"stream: Eicar-Test-Signature FOUND\0" if b"EICAR" in self.got else b"stream: OK\0")
        await writer.drain()
        writer.close()


async def test_uploads_are_scanned_and_never_accepted_unscanned(people, db, monkeypatch):
    async def send(data, name="a.csv"):
        return await people.admin.send("POST", "/files", files={"file": (name, data, "text/csv")})

    async with Clamd() as scanner:
        monkeypatch.setattr(get_settings(), "CLAMAV_HOST", "127.0.0.1")
        monkeypatch.setattr(get_settings(), "CLAMAV_PORT", scanner.port)
        big = "full_name\n" + "Sok Dara\n" * 20_000
        await upload(people.admin, big)
        assert scanner.got == big.encode()
        before = await count(db, StoredFile)
        assert code(await send(b"full_name\nEICAR")) == "FILE_REJECTED"
        assert "Infected file refused" in await titles(people.admin)
    assert code(await send(b"full_name\nSok")) == "SCANNER_UNAVAILABLE"
    assert await count(db, StoredFile) == before


@pytest.mark.parametrize("data", [b"PK\x03\x04zip", b"MZprogram", b"%PDF-1.7", b"a,b\n1,\x00"])
async def test_renamed_files_are_refused(people, data):
    r = await people.admin.send("POST", "/files", files={"file": ("a.csv", data, "text/csv")})
    assert r.status_code == 422 and code(r) == "INVALID_FILE"


# ------------------------------------------------------------------ object storage
async def test_failing_storage_is_reported_and_nothing_is_kept_elsewhere(people, db, monkeypatch):
    s = get_settings()
    for name, value in {"MINIO_ENDPOINT": "127.0.0.1:1", "MINIO_ACCESS_KEY": "a", "MINIO_SECRET_KEY": "b"}.items():
        monkeypatch.setattr(s, name, value)
    before = await count(db, StoredFile)
    r = await people.admin.send("POST", "/files", files={"file": ("a.csv", b"full_name\nSok", "text/csv")})
    assert r.status_code == 503 and code(r) == "STORAGE_UNAVAILABLE" and await count(db, StoredFile) == before
    with pytest.raises(AppException):
        await storage_service.load_object("k", "MINIO")

    calls, real = [], httpx.AsyncClient

    def answer(request):
        calls.append((request.method, request.url.path))
        return httpx.Response(404 if len(calls) == 1 else 200, content=b"data")

    monkeypatch.setattr(storage_service.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(answer)))
    assert await storage_service.store_object("t/f.csv", b"x", "text/csv") == "MINIO"
    assert calls == [("PUT", "/crm-uploads/t/f.csv"), ("PUT", "/crm-uploads"), ("PUT", "/crm-uploads/t/f.csv")]  # the bucket is made on first use
    assert await storage_service.load_object("t/f.csv", "MINIO") == b"data"


# ------------------------------------------------------------------ background work (NFR-16, NFR-38, NFR-39)
async def test_failing_job_waits_longer_alerts_and_recovers(people, db, monkeypatch):
    calls, broken = [], True

    async def job(_):
        calls.append(1)
        if broken:
            raise ConnectionError("private detail")

    monkeypatch.setattr(worker, "JOBS", {"probe": job})
    waits = []
    for n in range(1, 4):
        assert await count(db, Notification, Notification.topic == "job:probe") == 0
        await worker.run_frequent_jobs()
        row = (await db.execute(select(JobFailure).where(JobFailure.job_name == "probe").execution_options(populate_existing=True))).scalar_one()
        assert row.failures == n and row.last_error == "ConnectionError"
        waits.append(round((row.next_attempt_at - row.last_failed_at) / timedelta(minutes=1)))
        await worker.run_frequent_jobs()  # not due yet: nothing happens
        await db.execute(update(JobFailure).values(next_attempt_at=utc_now()), execution_options=STATE)
        await db.commit()
    assert waits == [1, 2, 4] and await count(db, Notification, Notification.topic == "job:probe") >= 1
    shown = await people.admin.data("/jobs")
    assert [f["job_name"] for f in shown["failing"]] == ["probe"] and "private detail" not in json.dumps(shown)
    assert (await people.seller.get("/jobs")).status_code == 403
    assert (await people.outsider.data("/jobs"))["failing"][0]["job_name"] == "probe"  # each workspace has its own row
    broken = False
    async with new_http() as http:
        await db.commit()
        monkeypatch.setattr(worker, "JOBS", {"probe": job})
        for slug_db in (db,):
            await slug_db.execute(update(JobFailure).values(next_attempt_at=utc_now()), execution_options=STATE)
            await slug_db.commit()
        await worker.run_frequent_jobs()
        assert await count(db, JobFailure) == 0
        page = await http.get("/metrics")
        assert page.status_code == 200 and 'crm_job_failures_total{job="probe"}' in page.text and 'crm_queue_depth{queue="outbox"}' in page.text


async def test_failed_daily_job_runs_again_the_same_day(db, monkeypatch):
    tries = []

    async def job(_):
        tries.append(1)
        if len(tries) <= 2:  # once in each workspace
            raise ValueError
        return "done"

    monkeypatch.setattr(housekeeping, "JOBS", {"nightly": job})
    await housekeeping.run_daily_jobs()
    assert await count(db, BackgroundJobRun, BackgroundJobRun.job_name == "nightly") == 0
    await db.execute(update(JobFailure).values(next_attempt_at=utc_now()), execution_options=STATE)
    await db.commit()
    await housekeeping.run_daily_jobs()
    await housekeeping.run_daily_jobs()
    run = (await db.execute(select(BackgroundJobRun).where(BackgroundJobRun.job_name == "nightly", BackgroundJobRun.run_on == local_today()))).scalar_one()
    assert (run.status, run.summary) == ("SUCCESS", "done")


async def test_logs_name_request_and_workspace_but_no_person(people, caplog):
    lines = []

    class Keep(logging.Handler):
        def emit(self, record):
            lines.append(JsonFormatter().format(record))

    keep = Keep()
    logging.getLogger("crm").addHandler(keep)
    try:
        r = await people.seller.get("/leads?q=someone@secret.test", headers={"X-Request-ID": "trace-me-123"})
        await people.seller.post("/callbacks/" + "a" * 64, {})
    finally:
        logging.getLogger("crm").removeHandler(keep)
    line = next(json.loads(x) for x in lines if "/leads" in x)
    assert r.status_code == 200 and line["request_id"] == "trace-me-123" and uuid.UUID(line["tenant_id"]) and line["status"] == 200
    assert "secret.test" not in "".join(lines) and "a" * 64 not in "".join(lines)


async def test_answers_carry_a_strict_policy(http):
    r = await http.get("/health/live")
    assert "default-src 'none'" in r.headers["Content-Security-Policy"] and r.headers["X-Content-Type-Options"] == "nosniff"


async def test_field_key_can_be_replaced(people, monkeypatch):
    """SEC-16: old values stay readable, are rewritten, and then no longer need the old key."""
    old = crypto.encrypt("012 345 678")
    monkeypatch.setattr(get_settings(), "FIELD_KEYS", "second-key")
    both = crypto._field_keys()
    (new_mark, new_key), first = both.items()
    assert crypto.decrypt(old) == "012 345 678"
    assert crypto.encrypt("x").startswith(f"{new_mark}:") and new_mark != "v1"
    owner = create_async_engine(os.environ.get("TEST_OWNER_DATABASE_URL") or engine.url)
    assert await reencrypt(owner) > 0
    assert await reencrypt(owner) == 0
    monkeypatch.setattr(crypto, "_field_keys", lambda: {new_mark: new_key})
    assert (await people.seller.data("/channels?page_size=1"))[0]["address"]
    with pytest.raises(RuntimeError):
        crypto.decrypt(old)
    monkeypatch.setattr(crypto, "_field_keys", lambda: dict([first, (new_mark, new_key)]))
    await reencrypt(owner)  # back to the first key for the tests that follow
    await owner.dispose()
