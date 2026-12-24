"""SEC-33: a platform operator sees a workspace only by request, with approval, for a limited time, and in full view of it."""
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.models.access import SupportGrant, User
from app.models.base import utc_now
from app.models.platform import Notification
from app.services import audit, support_access
from tests.conftest import API, OTHER, Caller, code, count, new_http, raw_login, refresh
from tests.sales import new_deal
from tests.test_accounts import new_account

OPERATOR = "dara@operator.test"


async def asked(people, operator=OPERATOR):
    id_ = await support_access.request("tonle", operator, "Ticket 12: the import fails")
    return await people.admin.data(f"/support-grants/{id_}")


async def approved(people, operator=OPERATOR, role="DATA_STEWARD", hours=2, **extra):
    grant = await asked(people, operator)
    branch = next(b["id"] for b in await people.admin.data("/branches") if b["branch_code"] == "PP")
    r = await people.admin.post(f"/support-grants/{grant['id']}/approve", {"row_version": grant["row_version"], "branch_id": branch, "role": role, "hours": hours, **extra})
    assert r.status_code == 200, r.text
    return r.json()["data"]


async def enter(operator=OPERATOR):
    link = await support_access.sign_in_link("tonle", operator)
    http = new_http()
    r = await http.post(f"{API}/support-grants/open", json={"token": link.split("#")[1]})
    assert r.status_code == 200, r.text
    return Caller(http, r.json()["data"], "tonle", "", "", None), link.split("#")[1]


async def test_nothing_opens_without_approval(people, db):
    grant = await asked(people, "early@operator.test")
    assert (grant["state"], grant["reason"]) == ("REQUESTED", "Ticket 12: the import fails")
    assert await count(db, Notification, Notification.href == f"/support-grants?open={grant['id']}") >= 1
    with pytest.raises(support_access.SupportError):
        await support_access.sign_in_link("tonle", "early@operator.test")
    r = await people.admin.post(f"/support-grants/{grant['id']}/decline", {"row_version": grant["row_version"]})
    assert r.json()["data"]["status"] == "DECLINED"
    with pytest.raises(support_access.SupportError):
        await support_access.sign_in_link("tonle", "early@operator.test")
    assert code(await people.admin.post(f"/support-grants/{grant['id']}/decline", {"row_version": r.json()["data"]["row_version"]})) == "INVALID_STATE"
    for bad in (("nowhere", OPERATOR, "A long enough reason"), ("tonle", "dara", "A long enough reason"), ("tonle", OPERATOR, "short")):
        with pytest.raises(support_access.SupportError):
            await support_access.request(*bad)


async def test_only_the_administrator_decides(people):
    grant = await asked(people, "who@operator.test")
    for who in (people.manager, people.auditor, people.steward):
        assert (await who.get("/support-grants")).status_code == 403
        assert (await who.post(f"/support-grants/{grant['id']}/approve", {"row_version": 1})).status_code in (403, 422)
    assert (await people.outsider.get(f"/support-grants/{grant['id']}")).status_code == 404
    branch = (await people.admin.data("/branches"))[0]["id"]
    body = {"row_version": grant["row_version"], "branch_id": branch, "role": "DATA_STEWARD", "hours": 2}
    for wrong in ({"role": "TENANT_ADMINISTRATOR"}, {"role": "SALES_MANAGER"}, {"hours": 25}, {"hours": 0}, {"branch_id": grant["id"]}):
        assert (await people.admin.post(f"/support-grants/{grant['id']}/approve", {**body, **wrong})).status_code == 422, wrong


async def test_the_operator_looks_and_is_seen(people, db):
    account = await new_account(people, "Watched Ltd")
    await approved(people)
    operator, token = await enter()
    me = await operator.data("/auth/me")
    assert me["full_name"] == f"Support: {OPERATOR}" and me["support"]["operator"] == OPERATOR and me["support"]["may_change"] is False
    assert me["permissions"]["acc"] == {**me["permissions"]["acc"], "view": True, "create": False, "update": False, "manage": False}
    assert (await operator.data(f"/accounts/{account['id']}"))["legal_name"] == "Watched Ltd"
    refused = await operator.patch(f"/accounts/{account['id']}", {"row_version": account["row_version"], "province": "Kep"})
    assert refused.status_code == 403
    assert (await operator.get("/opportunities")).status_code == 403  # not the role's business
    assert (await operator.get("/support-grants")).status_code == 403
    # Everything that was asked for is in the workspace's own trail, refusals too, and the trail still holds.
    grant = next(g for g in await people.admin.data("/support-grants?page_size=100") if g["operator"] == OPERATOR)
    seen = [(h["after"]["method"], h["after"]["path"]) for h in await people.admin.data(f"/support-grants/{grant['id']}/history") if h["action"] == "support_request"]
    assert ("GET", f"{API}/accounts/{account['id']}") in seen and ("PATCH", f"{API}/accounts/{account['id']}") in seen and ("GET", f"{API}/opportunities") in seen
    assert await audit.verify_chain(db) is None
    # The link worked once.
    async with new_http() as http:
        assert code(await http.post(f"{API}/support-grants/open", json={"token": token})) == "INVALID_LINK"
        assert code(await http.post(f"{API}/support-grants/open", json={"token": "x" * 50})) == "INVALID_LINK"


async def test_ending_the_grant_stops_the_next_request(people, db):
    grant = await approved(people, "end@operator.test")
    operator, _ = await enter("end@operator.test")
    unused = (await support_access.sign_in_link("tonle", "end@operator.test")).split("#")[1]
    assert (await operator.get("/accounts")).status_code == 200
    current = await people.admin.data(f"/support-grants/{grant['id']}")
    r = await people.admin.post(f"/support-grants/{grant['id']}/end", {"row_version": current["row_version"]})
    assert r.status_code == 200 and r.json()["data"]["state"] == "ENDED"
    assert (await operator.get("/accounts")).status_code == 401
    assert (await refresh(operator.http, operator.user_id)).status_code == 401
    async with new_http() as http:
        assert code(await http.post(f"{API}/support-grants/open", json={"token": unused})) == "INVALID_LINK"


async def test_time_ends_it_as_well(people, db):
    grant = await approved(people, "late@operator.test", hours=1)
    operator, _ = await enter("late@operator.test")
    assert (await operator.get("/accounts")).status_code == 200
    past = update(SupportGrant).where(SupportGrant.operator == "late@operator.test").values(expires_at=utc_now() - timedelta(seconds=1))
    await db.execute(past, execution_options={"synchronize_session": False})
    await db.commit()
    assert (await operator.get("/accounts")).status_code == 401
    assert (await people.admin.data(f"/support-grants/{grant['id']}"))["state"] == "EXPIRED"
    with pytest.raises(support_access.SupportError):
        await support_access.sign_in_link("tonle", "late@operator.test")
    assert await support_access.end_expired(db) == 1
    await db.commit()
    assert (await people.admin.data(f"/support-grants/{grant['id']}"))["state"] == "ENDED"
    member = (await db.execute(select(User).where(User.full_name == "Support: late@operator.test"))).scalar_one()
    assert member.active is False


async def test_changes_only_when_the_administrator_said_so(people, db):
    account = await new_account(people, "Corrected Ltd")
    await approved(people, "fix@operator.test", may_change=True)
    operator, _ = await enter("fix@operator.test")
    r = await operator.patch(f"/accounts/{account['id']}", {"row_version": account["row_version"], "province": "Kep"})
    assert r.status_code == 200, r.text
    history = await people.steward.data(f"/accounts/{account['id']}/history")
    assert history[0]["actor_name"] == "Support: fix@operator.test"


async def test_the_temporary_member_cannot_grow(people, http, db):
    """No password sign-in, no stronger role, no work assigned."""
    await approved(people, "grow@operator.test", role="SUPPORT_AGENT")
    member = (await db.execute(select(User).where(User.full_name == "Support: grow@operator.test"))).scalar_one()
    reset = await people.admin.patch(f"/users/{member.id}", {"row_version": member.row_version, "password": "Welcome2026"})
    assert reset.status_code in (200, 422)
    assert code(await raw_login(http, member.login_email, "Welcome2026")) == "INVALID_CREDENTIALS"
    ship = next(m for m in await people.admin.data(f"/memberships?filter=user_id:{member.id}"))
    assert code(await people.admin.patch(f"/memberships/{ship['id']}", {"row_version": ship["row_version"], "role": "TENANT_ADMINISTRATOR"})) == "SUPPORT_MEMBER"
    branch = next(b["id"] for b in await people.admin.data("/branches") if b["branch_code"] != "PP")
    assert code(await people.admin.post("/memberships", {"user_id": str(member.id), "branch_id": branch, "role": "SALES_MANAGER"})) == "SUPPORT_MEMBER"
    assert "grow@" not in str((await people.agent.get("/queues/owners")).json())


async def test_other_workspaces_stay_closed(people):
    deal = await new_deal(people, "Private Ltd")
    await approved(people, "one@operator.test")
    with pytest.raises(support_access.SupportError):
        await support_access.sign_in_link(OTHER, "one@operator.test")
    operator, _ = await enter("one@operator.test")
    assert (await operator.get(f"/accounts/{deal['account_id']}")).status_code == 200
    assert await count_audit(people, "support_request") >= 1


async def count_audit(people, action):
    return len(await people.auditor.data(f"/audit-events?filter=action:{action}"))
