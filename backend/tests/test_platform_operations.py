"""Sign-in key replacement, log files, maintenance notices, the alert on workspace crossings and the API description."""
import json
import logging
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import jwt
import pytest
from sqlalchemy import select

from app.api.v1 import notifications
from app.core import logs, metrics
from app.core.config import get_settings
from app.core.security import create_token, decode_token
from app.core.tenancy import TenantCrossingError
from app.models.platform import Notification
from app.services import jobs, maintenance, security_alerts


def test_sec_03_replacing_the_signing_key_signs_nobody_out(monkeypatch):
    s, ids = get_settings(), (uuid.uuid4(), uuid.uuid4())
    old = s.JWT_SECRET_KEY
    token = create_token("access", *ids, timedelta(minutes=5))
    monkeypatch.setattr(s, "JWT_SECRET_KEY", "new" * 20)
    monkeypatch.setattr(s, "JWT_PREVIOUS_SECRET_KEY", old)
    assert decode_token(token, "access")["sub"] == str(ids[1])
    fresh = create_token("access", *ids, timedelta(minutes=5))
    assert jwt.get_unverified_header(fresh)["kid"] != jwt.get_unverified_header(token)["kid"]
    monkeypatch.setattr(s, "JWT_PREVIOUS_SECRET_KEY", "")
    assert decode_token(fresh, "access")
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(token, "access")


def test_sec_29_one_log_file_per_day(tmp_path):
    handler = logs.DailyFile(str(tmp_path))
    handler.setFormatter(logs.JsonFormatter())
    for day in (1, 1, 2):
        record = logging.LogRecord("crm", logging.INFO, "", 0, {"note": "ភាសាខ្មែរ"}, None, None)
        record.created = datetime(2026, 12, day, 12, tzinfo=timezone.utc).timestamp()
        handler.emit(record)
    files = sorted(tmp_path.iterdir())
    assert [f.name for f in files] == ["api-2026-12-01.jsonl", "api-2026-12-02.jsonl"]
    lines = files[0].read_text("utf-8").splitlines()
    assert len(lines) == 2 and json.loads(lines[0])["note"] == "ភាសាខ្មែរ"


async def test_nfr_11_everyone_hears_about_maintenance_72_hours_ahead(people):
    now = datetime.now(ZoneInfo(get_settings().TZ)).replace(tzinfo=None, second=0, microsecond=0)
    for start, minutes in ((now + timedelta(hours=71), 60), (now - timedelta(hours=1), 60), (now + timedelta(days=5), 0)):
        with pytest.raises(ValueError):
            await maintenance.announce(start, minutes)
    start = (now + timedelta(days=4)).replace(hour=22, minute=0)
    assert await maintenance.announce(start, 60) >= 10
    await maintenance.announce(start, 180)  # corrected: only this one stays unread
    for caller in (people.seller, people.outsider):
        unread = (await caller.data("/notifications?unread_only=true"))["items"]
        mine = [n for n in unread if n["title"] == "Planned maintenance"]
        assert [n["message"] for n in mine] == [f"{start:%Y-%m-%d} 22:00 – {start + timedelta(days=1):%Y-%m-%d} 01:00"]
    await maintenance.announce(now + timedelta(hours=1), 5, urgent=True)
    assert "Urgent maintenance" in [n["title"] for n in (await people.agent.data("/notifications?unread_only=true"))["items"]]


async def test_sec_24_a_workspace_crossing_tells_only_its_administrators(people, db, monkeypatch):
    def stop(*args, **kwargs):
        raise TenantCrossingError("Row belongs to another tenant")

    before = metrics.CROSSINGS._value.get()
    with monkeypatch.context() as m:
        m.setattr(notifications, "ok", stop)
        for _ in range(2):
            r = await people.seller.get("/notifications")
            assert r.status_code == 500 and "tenant" not in r.text.lower()
    assert metrics.CROSSINGS._value.get() == before + 2
    title = "Access to another workspace was stopped"
    rows = (await db.execute(select(Notification.user_id).where(Notification.title == title))).scalars().all()
    assert [str(u) for u in rows] == [people.admin.user_id]  # once while unread
    assert title not in [n["title"] for n in (await people.outsider.data("/notifications"))["items"]]


async def test_sec_24_background_work_is_covered_and_other_errors_are_not(db):
    before = metrics.CROSSINGS._value.get()
    await jobs.failed(db.info["tenant_id"], "crossing-test", TenantCrossingError("x"))
    assert metrics.CROSSINGS._value.get() == before + 1
    await security_alerts.crossing(None, ValueError("x"))
    assert metrics.CROSSINGS._value.get() == before + 1


def test_nfr_22_the_api_description_can_be_written():
    out = subprocess.run([sys.executable, "-m", "app.cli", "openapi"], capture_output=True, check=True).stdout
    assert all(p.startswith(("/api/v1/", "/health/")) for p in json.loads(out)["paths"])
