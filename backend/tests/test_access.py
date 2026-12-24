"""M01 acceptance: AC-001 to AC-012."""
import re
import time
import uuid
from datetime import datetime, timedelta

import jwt
import pytest
from sqlalchemy import select, update

from app.core import rbac, security
from app.core.config import get_settings
from app.core.security import generate_totp_code
from app.models.access import AccessEvent, Branch, Membership, RefreshToken, Tenant, User
from app.models.base import utc_now
from app.services import seed
from app.services.auth import COOKIE
from app.services.lookup import routable_branches
from app.services.tenants import ProvisioningError, provision, reset_password
from tests.conftest import API, IS_POSTGRES, PASSWORDS, SLUG, OwnerSession, code, count, new_http, new_member, raw_login, refresh, sign_in

BAD = "00000000-0000-4000-8000-000000000000"


async def test_ac_001_manager_without_second_factor_gets_no_token(people, http):
    r = await raw_login(http, "manager@tonle.test", PASSWORDS["manager@tonle.test"])
    assert r.status_code == 200 and r.json()["data"] == {"mfa_required": True}
    assert "access_token" not in r.text and not r.cookies
    r = await raw_login(http, "manager@tonle.test", PASSWORDS["manager@tonle.test"], totp_code="000000")
    assert r.status_code == 401 and code(r) == "INVALID_MFA" and "access_token" not in r.text


async def test_authenticator_code_works_once(people, http):
    m = people.manager
    totp = generate_totp_code(m.secret, for_time=int(time.time()) + 30)
    assert "access_token" in (await raw_login(http, m.email, m.password, totp_code=totp)).json()["data"]
    assert (await raw_login(http, m.email, m.password, totp_code=totp)).status_code == 401


async def test_first_sign_in_of_an_mfa_role_only_allows_enrollment(people, http):
    await new_member(people, "new.manager@tonle.test", rbac.MANAGER)
    body = (await raw_login(http, "new.manager@tonle.test", "Welcome2026")).json()["data"]
    assert body["mfa_enrollment_required"] and "access_token" not in body
    r = await http.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {body['enrollment_token']}"})
    assert r.status_code == 401


async def test_ac_002_disabling_a_member_ends_both_sessions(people):
    user, _ = await new_member(people, "leaver@tonle.test")
    one, two = await sign_in("leaver@tonle.test", "Welcome2026"), await sign_in("leaver@tonle.test", "Welcome2026")
    assert (await one.get("/auth/me")).status_code == (await two.get("/auth/me")).status_code == 200
    r = await people.admin.post("/tenants/disable", {"user_id": user["id"], "reason": "Left the company", "row_version": user["row_version"]})
    assert r.status_code == 200 and r.json()["data"]["sessions_revoked"] == 2
    assert (await one.get("/auth/me")).status_code == (await two.get("/auth/me")).status_code == 401
    assert (await refresh(one.http, user["id"])).status_code == 401
    assert (await raw_login(new_http(), "leaver@tonle.test", "Welcome2026")).status_code == 401


async def test_ac_003_other_tenant_is_404_without_values(people):
    theirs = (await people.outsider.data("/tenants"))[0]
    r = await people.admin.get(f"/tenants/{theirs['id']}")
    assert r.status_code == 404 and theirs["slug"] not in r.text and theirs["display_name"] not in r.text
    assert [t["slug"] for t in await people.admin.data("/tenants")] == [SLUG]


async def test_ac_004_repeated_slug_creates_nothing(database):
    async with OwnerSession() as db:
        before = await count(db, Tenant)
        with pytest.raises(ProvisioningError):
            await provision(db, "Tonle", "Copy", "X", "X", "x@x.test", "X", "Strong2026pass")
        await db.rollback()
        assert await count(db, Tenant) == before


@pytest.mark.parametrize("path,body,missing,model", [
    ("/branches", {"city": "Kep"}, "branch_code", Branch),
    ("/users", {"active": True, "full_name": "X", "password": "Welcome2026"}, "login_email", User),
    ("/memberships", {"branch_id": BAD, "role": rbac.SELLER}, "user_id", Membership),
], ids=["ac_005", "ac_007", "ac_009"])
async def test_missing_required_field_inserts_nothing(people, db, path, body, missing, model):
    before = await count(db, model)
    r = await people.admin.post(path, body)
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == missing
    assert await count(db, model) == before


async def test_ac_006_disabled_branch_receives_no_assignment(people, db):
    branch = await people.admin.make("/branches", branch_code="OFF", city="Poipet")
    await people.admin.patch(f"/branches/{branch['id']}", {"active": False, "row_version": branch["row_version"]})
    user = await people.admin.make("/users", login_email="idle@tonle.test", active=True, full_name="Idle", password="Welcome2026")
    r = await people.admin.post("/memberships", {"user_id": user["id"], "branch_id": branch["id"], "role": rbac.SELLER})
    assert r.status_code == 422 and code(r) == "INACTIVE_BRANCH"
    assert "OFF" not in {b.branch_code for b in (await db.execute(routable_branches())).scalars()}


async def test_ac_008_role_cannot_change_through_profile(people):
    u = (await people.admin.data("/users?q=seller@tonle"))[0]
    r = await people.admin.patch(f"/users/{u['id']}", {"role": rbac.ADMIN, "row_version": u["row_version"]})
    assert r.status_code == 422
    assert (await people.seller.data("/auth/me"))["role"] == rbac.SELLER


async def test_ac_010_member_of_pp_cannot_open_sr(people):
    sr = next(b for b in await people.admin.data("/branches") if b["branch_code"] == "SR")
    r = await people.seller.post("/auth/switch-branch", {"branch_id": sr["id"]})
    assert r.status_code == 403 and code(r) == "BRANCH_ACCESS_DENIED"
    assert "BRANCH_DENIED" in {e["outcome"] for e in await people.admin.data("/access-events")}


async def test_member_of_two_branches_can_switch(people):
    user, _ = await new_member(people, "both@tonle.test")
    sr = next(b for b in await people.admin.data("/branches") if b["branch_code"] == "SR")
    await people.admin.make("/memberships", user_id=user["id"], branch_id=sr["id"], role=rbac.AGENT)
    c = await sign_in("both@tonle.test", "Welcome2026")
    await c.post("/auth/change-password", {"current_password": "Welcome2026", "new_password": "Changed2026x"})
    assert (await c.data("/auth/me"))["role"] == rbac.SELLER
    assert (await c.post("/auth/switch-branch", {"branch_id": sr["id"]})).status_code == 200
    me = await c.data("/auth/me")
    assert me["role"] == rbac.AGENT and me["branch_id"] == sr["id"]


async def test_ac_012_failed_login_stores_no_password(people, http, db):
    secret = "Hunter2-Hunter2"
    assert (await raw_login(http, "nobody@tonle.test", secret)).status_code == 401
    r = await raw_login(http, "seller@tonle.test", secret)
    assert r.status_code == 401 and secret not in r.text
    for e in (await db.execute(select(AccessEvent))).scalars():
        assert secret not in " ".join(str(getattr(e, c.name)) for c in AccessEvent.__table__.columns)
        assert "nobody@" not in (e.attempted_login or "")


async def test_wrong_user_and_wrong_password_look_the_same(people, http):
    rs = [await raw_login(http, "nobody@tonle.test", "Wrong2026xx"), await raw_login(http, "agent@tonle.test", "Wrong2026xx"),
          await raw_login(http, "agent@tonle.test", "Wrong2026xx", workspace="no-such-place")]
    bodies = [{**r.json()["error"], "request_id": None} for r in rs]
    assert {r.status_code for r in rs} == {401} and bodies[0] == bodies[1] == bodies[2]


async def test_five_failures_lock_the_account(people, http):
    await new_member(people, "locked@tonle.test")
    for _ in range(5):
        await raw_login(http, "locked@tonle.test", "Wrong2026xx")
    assert (await raw_login(http, "locked@tonle.test", "Welcome2026")).status_code == 401
    assert "ACCOUNT_LOCKED" in {e["outcome"] for e in await people.admin.data("/access-events")}


async def test_refresh_rotates_and_reuse_ends_the_session(people):
    await new_member(people, "rotate@tonle.test")
    c = await sign_in("rotate@tonle.test", "Welcome2026")
    old, url = c.http.cookies[COOKIE], f"{API}/users/{c.user_id}/refresh"
    csrf = c.http.cookies["crm_csrf"]
    assert code(await c.http.post(url)) == "CSRF_FAILED" and code(await refresh(c.http, c.user_id, **{"X-CSRF-Token": "0" * 64})) == "CSRF_FAILED"
    r = await refresh(c.http, c.user_id)
    assert r.status_code == 200 and "refresh" not in r.text and c.http.cookies[COOKIE] != old
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api/v1/users" in cookie
    c.token = r.json()["data"]["access_token"]
    assert (await c.get("/auth/me")).status_code == 200
    thief = await new_http().post(url, headers={"Cookie": f"{COOKIE}={old}", "X-CSRF-Token": csrf})
    assert thief.status_code == 401
    assert (await c.get("/auth/me")).status_code == 401  # theft suspected, so the whole session ended


async def test_known_and_personal_passwords_are_refused(people):
    row, _ = await new_member(people, "sokha@tonle.test")
    c = await sign_in("sokha@tonle.test", "Welcome2026")
    for bad in ("Password123", "qwertyuiop", "aaaaaaaaaa11", "Sokha-20262026", "short"):
        r = await c.post("/auth/change-password", {"current_password": "Welcome2026", "new_password": bad})
        assert r.status_code == 422, bad
    r = await c.post("/auth/change-password", {"current_password": "Welcome2026", "new_password": "three quiet rivers"})
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"] == "no-store" and (await c.get("/auth/me")).headers["cache-control"] == "no-store"


async def test_cookies_are_protected_by_their_name_over_https(people, monkeypatch):
    monkeypatch.setattr(get_settings(), "COOKIE_SECURE", True)
    row, _ = await new_member(people, "https@tonle.test")
    http = new_http()
    r = await raw_login(http, "https@tonle.test", "Welcome2026")
    given = r.headers.get_list("set-cookie")
    assert given[0].startswith("__Secure-crm_refresh=") and given[1].startswith("__Host-crm_csrf=")
    assert all("secure" in c.lower() for c in given) and "Path=/;" in given[1] and "domain" not in given[1].lower()
    url = f"{API}/users/{row['id']}"
    pairs = dict(c.split(";")[0].split("=", 1) for c in given)
    cookie = "; ".join(f"{k}={v}" for k, v in pairs.items())
    r = await new_http().post(f"{url}/refresh", headers={"Cookie": cookie, "X-CSRF-Token": pairs["__Host-crm_csrf"]})
    assert r.status_code == 200, r.text
    r = await new_http().post(f"{url}/logout", headers={"Authorization": f"Bearer {r.json()['data']['access_token']}"})
    assert all("secure" in c.lower() and "max-age=0" in c.lower() for c in r.headers.get_list("set-cookie"))


async def test_a_token_for_something_else_is_refused():
    key, kid = security._signing_key(get_settings().JWT_SECRET_KEY)
    claims = {"sub": "x", "tid": "y", "type": "access", "exp": 4102444800}
    for extra in ({}, {"aud": "another-service"}):
        with pytest.raises(jwt.InvalidTokenError):
            security.decode_token(jwt.encode({**claims, **extra}, key, algorithm="EdDSA", headers={"kid": kid}), "access")


async def test_own_sessions_are_listed_and_ended_with_the_password(people, db):
    await new_member(people, "devices@tonle.test")
    first, second, third = [await sign_in("devices@tonle.test", "Welcome2026") for _ in range(3)]
    rows = await first.data("/auth/sessions")
    assert len(rows) == 3 and [r["current"] for r in rows].count(True) == 1 and "token" not in str(rows)
    mine = next(r["id"] for r in rows if r["current"])
    other = next(r["id"] for r in await second.data("/auth/sessions") if r["current"])
    body = {"current_password": "Welcome2026", "session_id": other}
    assert code(await first.post("/auth/sessions/end", {**body, "current_password": "wrong"})) == "INVALID_CREDENTIALS"
    assert (await second.get("/auth/me")).status_code == 200
    # Neither somebody else's session nor one's own can be ended here.
    assert (await people.seller.post("/auth/sessions/end", {"current_password": PASSWORDS["seller@tonle.test"], "session_id": other})).status_code == 404
    assert (await first.post("/auth/sessions/end", {**body, "session_id": mine})).status_code == 404
    assert (await first.post("/auth/sessions/end", body)).json()["data"] == {"ended": 1}
    assert (await second.get("/auth/me")).status_code == 401 and (await refresh(second.http, second.user_id)).status_code == 401
    assert (await third.get("/auth/me")).status_code == 200
    assert (await first.post("/auth/sessions/end", {"current_password": "Welcome2026"})).json()["data"] == {"ended": 1}
    assert (await third.get("/auth/me")).status_code == 401
    assert [r["id"] for r in await first.data("/auth/sessions")] == [mine]
    # One that was idle for too long is over as well.
    await db.execute(update(RefreshToken).where(RefreshToken.session_id == uuid.UUID(mine)).values(expires_at=utc_now()), execution_options={"synchronize_session": False})
    await db.commit()
    assert await first.data("/auth/sessions") == []


async def test_temporary_password_ends(people, http, db):
    row, _ = await new_member(people, "late@tonle.test")
    seen = await people.admin.data(f"/users/{row['id']}")
    assert timedelta(days=6) < datetime.fromisoformat(seen["temporary_until"]) - utc_now() <= timedelta(days=7)

    async def let_it_end():
        await db.execute(update(User).where(User.login_email == "late@tonle.test").values(temporary_until=utc_now()), execution_options={"synchronize_session": False})
        await db.commit()

    await let_it_end()
    assert code(await raw_login(http, "late@tonle.test", "Welcome2026")) == "TEMPORARY_PASSWORD_ENDED"
    assert code(await raw_login(http, "late@tonle.test", "Wrong2026xx")) != "TEMPORARY_PASSWORD_ENDED"  # only for somebody who knows it
    r = await people.admin.patch(f"/users/{row['id']}", {"row_version": (await people.admin.data(f"/users/{row['id']}"))["row_version"], "password": "Another2026"})
    assert r.status_code == 200, r.text
    c = await sign_in("late@tonle.test", "Another2026")
    assert (await c.post("/auth/change-password", {"current_password": "Another2026", "new_password": "Changed2026x"})).status_code == 200
    assert (await people.admin.data(f"/users/{row['id']}"))["temporary_until"] is None
    assert (await raw_login(http, "late@tonle.test", "Changed2026x")).status_code == 200


async def test_operator_can_rescue_a_locked_out_administrator(people, http):
    await new_member(people, "rescue@tonle.test")
    before = await sign_in("rescue@tonle.test", "Welcome2026")
    async with OwnerSession() as own:
        with pytest.raises(ProvisioningError):
            await reset_password(own, SLUG, "nobody@tonle.test", "Rescued2026")
    async with OwnerSession() as own:
        await reset_password(own, SLUG, "Rescue@tonle.test", "Rescued2026")
    assert (await before.get("/auth/me")).status_code == 401
    assert (await raw_login(http, "rescue@tonle.test", "Welcome2026")).status_code == 401
    c = await sign_in("rescue@tonle.test", "Rescued2026")
    assert code(await c.get("/accounts")) == "PASSWORD_CHANGE_REQUIRED"
    assert "PASSWORD_RESET_BY_OPERATOR" in {e["outcome"] for e in await people.admin.data("/access-events")}


async def test_refresh_refuses_foreign_origins(people):
    c = people.seller
    assert (await c.http.post(f"{API}/users/{c.user_id}/refresh", headers={"Origin": "https://evil.test"})).status_code == 403


async def test_temporary_password_must_be_changed_first(people):
    await new_member(people, "fresh@tonle.test")
    c = await sign_in("fresh@tonle.test", "Welcome2026")
    assert code(await c.get("/accounts")) == "PASSWORD_CHANGE_REQUIRED"
    assert (await c.post("/auth/change-password", {"current_password": "Welcome2026", "new_password": "Changed2026x"})).status_code == 200
    assert (await c.get("/accounts")).status_code == 200


async def test_logout_ends_the_session(people):
    c = await sign_in("analyst@tonle.test", PASSWORDS["analyst@tonle.test"])
    assert (await c.post(f"/users/{people.seller.user_id}/logout")).status_code == 404
    assert (await c.post(f"/users/{c.user_id}/logout")).status_code == 200
    assert (await c.get("/auth/me")).status_code == 401


async def test_administrators_cannot_change_their_own_access(people):
    me = await people.admin.data(f"/users/{people.admin.user_id}")
    assert code(await people.admin.patch(f"/users/{me['id']}", {"active": False, "row_version": me["row_version"]})) == "SELF_CHANGE"
    m = (await people.admin.data(f"/memberships?filter=user_id:{me['id']}"))[0]
    assert code(await people.admin.patch(f"/memberships/{m['id']}", {"role": rbac.AUDITOR, "row_version": m["row_version"]})) == "SELF_CHANGE"


async def test_user_responses_hold_no_credentials(people):
    text = (await people.admin.get("/users")).text
    assert not re.search(r"argon2|mfa_secret|password_hash", text)


async def test_reset_mfa_forces_a_new_enrollment(people, http):
    await new_member(people, "phone.lost@tonle.test", rbac.AUDITOR)
    c = await sign_in("phone.lost@tonle.test", "Welcome2026")
    row = await people.admin.data(f"/users/{c.user_id}")
    r = await people.admin.post(f"/users/{c.user_id}/reset-mfa", {"reason": "Verified by video call", "row_version": row["row_version"]})
    assert r.status_code == 200 and not r.json()["data"]["mfa_enabled"]
    assert (await c.get("/auth/me")).status_code == 401
    assert (await raw_login(http, "phone.lost@tonle.test", "Welcome2026")).json()["data"]["mfa_enrollment_required"]


@pytest.mark.skipif(IS_POSTGRES, reason="same code path")
async def test_seeding_twice_adds_nothing(db):
    before = await count(db, User)
    async with OwnerSession() as again:
        await seed.seed_demo(again)
    assert await count(db, User) == before
