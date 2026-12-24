"""Cross-cutting rules: authentication, permissions, envelopes, idempotency, paging, limits."""
import asyncio
import uuid

import pytest

from app.core import rbac, ratelimit
from app.core.config import DEV_SECRET, Settings
from app.core.exceptions import AppException
from app.main import app
from app.services.addresses import AddressError, normalize
from app.services.files import safe_cell
from tests.conftest import API, PRODUCTION_HASHER, code

PUBLIC = {("GET", "/health/live"), ("GET", "/health/ready"), ("POST", f"{API}/tenants/login"), ("POST", f"{API}/users/{{id}}/refresh"),
          ("POST", f"{API}/auth/mfa/enroll"), ("POST", f"{API}/auth/mfa/confirm"), ("POST", f"{API}/unsubscribe"),
          ("POST", f"{API}/quote-offers/view"), ("POST", f"{API}/quote-offers/accept"), ("POST", f"{API}/callbacks/{{key}}"), ("POST", f"{API}/enquiries/{{key}}"),
          ("POST", f"{API}/support-grants/open")}


def endpoints():
    out = []
    for path, item in app.openapi()["paths"].items():
        out += [(m.upper(), path) for m in item]
    return out


async def test_every_other_endpoint_demands_a_session(http):
    assert len(endpoints()) > 345
    for method, path in endpoints():
        r = await http.request(method, path.replace("{id}", str(uuid.uuid4())), json={} if method != "GET" else None)
        if (method, path) in PUBLIC:
            assert r.status_code != 404
        else:
            assert r.status_code == 401, f"{method} {path} answered {r.status_code}"
            assert r.json()["error"]["request_id"] == r.headers["X-Request-ID"]


# One listing per module, against the SRS section 16 matrix.
@pytest.mark.parametrize("module,path", [("iam", "/users"), ("acc", "/accounts"), ("int", "/imports"), ("aud", "/audit-events"),
                                         ("lea", "/leads"), ("opp", "/opportunities"), ("act", "/tasks"), ("qte", "/quotes"), ("cns", "/preferences"),
                                         ("mkt", "/campaigns"), ("sup", "/cases"), ("ren", "/agreements"), ("rpt", "/reports")])
async def test_matrix_decides_who_may_list(people, module, path):
    for name in ("admin", "steward", "seller", "manager", "marketer", "agent", "auditor", "analyst"):
        caller = getattr(people, name)
        role = (await caller.data("/auth/me"))["role"]
        r = await caller.get(path)
        assert r.status_code == (200 if rbac.is_allowed(role, module, "view") else 403), f"{role} {path}"


async def test_view_only_roles_cannot_write(people):
    account = (await people.marketer.data("/accounts"))[0]
    r = await people.marketer.patch(f"/accounts/{account['id']}", {"province": "Kep", "row_version": account["row_version"]})
    assert r.status_code == 403


async def test_idempotency_key_replays_and_rejects_reuse(people):
    body, key = {"branch_code": "IDEM", "city": "Kep"}, {"Idempotency-Key": uuid.uuid4().hex}
    first = await people.admin.post("/branches", body, headers=key)
    again = await people.admin.post("/branches", body, headers=key)
    assert first.status_code == again.status_code == 201
    assert again.json() == first.json() and again.headers["Idempotency-Replayed"] == "true"
    other = await people.admin.post("/branches", {**body, "city": "Kampot"}, headers=key)
    assert other.status_code == 409 and code(other) == "IDEMPOTENCY_MISMATCH"


async def test_failed_request_frees_its_key(people):
    key = {"Idempotency-Key": uuid.uuid4().hex}
    assert (await people.admin.post("/branches", {"city": "Takeo"}, headers=key)).status_code == 422
    assert (await people.admin.post("/branches", {"branch_code": "TK", "city": "Takeo"}, headers=key)).status_code == 201


async def test_simultaneous_requests_with_one_key_write_once(people):
    key = {"Idempotency-Key": uuid.uuid4().hex}
    rs = await asyncio.gather(*(people.admin.post("/branches", {"branch_code": "TWIN", "city": "Kratie"}, headers=key) for _ in range(4)))
    assert {r.status_code for r in rs} <= {201, 409}
    assert len(await people.admin.data("/branches?q=TWIN")) == 1


async def test_stale_or_missing_version_is_refused(people):
    row = await people.admin.make("/branches", branch_code="VER", city="Pursat")
    path = f"/branches/{row['id']}"
    assert code(await people.admin.patch(path, {"city": "X"})) == "VERSION_REQUIRED"
    ok = await people.admin.patch(path, {"city": "Pailin"}, headers={"If-Match": f'"{row["row_version"]}"'})
    assert ok.status_code == 200 and ok.json()["data"]["row_version"] == row["row_version"] + 1
    stale = await people.admin.patch(path, {"city": "Lost update", "row_version": row["row_version"]})
    assert stale.status_code == 409 and code(stale) == "STALE_VERSION"
    assert (await people.admin.data(path))["city"] == "Pailin"
    assert [e["action"] for e in await people.admin.data(path + "/history")] == ["update", "create"]


async def test_lists_page_filter_and_sort(people):
    r = (await people.admin.get("/users?page_size=2&sort=-login_email")).json()
    assert len(r["data"]) == 2 and r["meta"]["total"] >= 9 and r["data"][0]["login_email"] > r["data"][1]["login_email"]
    assert (await people.admin.get("/users?page_size=101")).status_code == 422
    assert (await people.admin.get("/users?sort=password_hash")).status_code == 422
    assert (await people.admin.get("/users?filter=password_hash:x")).status_code == 422
    assert all(u["active"] for u in await people.admin.data("/users?filter=active:true"))
    assert await people.admin.data("/users?q=%25") == []  # wildcards are matched literally


async def test_unknown_fields_and_bad_ids_are_422(people):
    r = await people.admin.post("/branches", {"branch_code": "EX", "city": "Kep", "tenant_id": str(uuid.uuid4())})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "tenant_id"
    assert (await people.admin.get("/branches/not-a-uuid")).status_code == 422


async def test_health(http):
    assert (await http.get("/health/live")).status_code == 200
    assert (await http.get("/health/ready")).json()["status"] == "ready"


async def test_dashboard_and_notifications_answer_every_role(people):
    for caller in vars(people).values():
        await caller.data("/dashboard/summary")
        assert set(await caller.data("/notifications")) == {"items", "unread"}


async def test_rate_limiter_counts_per_bucket():
    for _ in range(3):
        await ratelimit.check("t", 3)
    with pytest.raises(AppException) as e:
        await ratelimit.check("t", 3)
    assert e.value.status_code == 429 and int(e.value.headers["Retry-After"]) > 0
    await ratelimit.check("other", 3)


def test_production_refuses_published_secrets():
    strong = {"JWT_SECRET_KEY": "a" * 40, "DATA_ENCRYPTION_KEY": "b" * 40}
    Settings(ENVIRONMENT="production", SEED_DEMO_DATA=False, **strong).assert_safe()
    for bad in ({"JWT_SECRET_KEY": DEV_SECRET}, {"DATA_ENCRYPTION_KEY": "short"}, {"SEED_DEMO_DATA": True},
                {"MESSAGE_TRANSPORT": "simulate"}, {"MESSAGE_TRANSPORT": "smtp"}, {"MESSAGE_TRANSPORT": "pigeon"}):
        with pytest.raises(RuntimeError):
            Settings(**{"ENVIRONMENT": "production", "SEED_DEMO_DATA": False, **strong, **bad}).assert_safe()


@pytest.mark.parametrize("medium,raw,country,expected", [
    ("phone", "012 345 678", "KH", "+85512345678"), ("phone", "+855 (0)12", None, None), ("phone", "012345678", None, None),
    ("phone", "+66 81 234 5678", None, "+66812345678"), ("email", " Dara@Example.TEST ", None, "Dara@example.test"),
    ("email", "no-at-sign", None, None), ("telegram", "@Sok_Dara", None, "@sok_dara"),
])
def test_address_normalization(medium, raw, country, expected):
    if expected is None:
        with pytest.raises(AddressError):
            normalize(medium, raw, country)
    else:
        assert normalize(medium, raw, country) == expected


def test_csv_cells_cannot_become_formulas():
    assert safe_cell("=1+1") == "'=1+1" and safe_cell("+855") == "'+855"
    assert safe_cell("សុខ ដារ៉ា") == "សុខ ដារ៉ា" and safe_cell(5) == 5


def test_password_hashing_parameters():
    """SEC-01"""
    h = PRODUCTION_HASHER
    assert (h.type.name, h.memory_cost, h.time_cost, h.parallelism) == ("ID", 65536, 3, 1)
