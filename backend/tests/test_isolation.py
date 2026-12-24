"""TS-003 to TS-014 and TS-017 to TS-034, TS-073 to TS-084: another workspace's record is 404 with no field values (AC-003, 011, 023, 125, 129, 131, 135)."""
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.tenancy import TenantContextError
from app.models.access import RecoveryCode, User
from app.models.accounts import Contact, Merge
from app.models.base import utc_now
from app.models.integration import Connector, OutboxEvent
from app.models.platform import JobFailure
from app.models.quotes import ExternalInvoice, QuoteLink
from app.services import support_access
from app.services.numbering import local_today
from app.services.outbox import enqueue, record_receipt
from tests.conftest import tenant_session
from tests.test_accounts import merge, new_account, new_contact
from tests.test_integration import act, rows_csv, staged

RESOURCES = [
    "branches", "users", "memberships", "access-events", "accounts", "sites", "contacts", "channels", "merges", "imports", "import-rows",
    "connectors", "outbox", "receipts", "audit-events", "exports", "support-grants", "rate-cards", "tax-codes", "retention-rules",
]
SALES = [
    "leads", "sources", "routing-rules", "qualifications", "conversions", "opportunities", "stages", "stage-events", "losses", "stakeholders",
    "tasks", "calls", "meetings", "reminders", "notes", "quotes", "products", "quote-lines", "approvals", "acceptances",
]
PRIVACY = ["preferences", "proofs", "withdrawals", "holds", "privacy-requests"]
SERVICE = {
    "marketer": ["campaigns", "segments", "templates", "recipients", "responses"], "agent": ["cases", "queues", "targets", "replies", "escalations"],
    "manager": ["invoices", "agreements", "milestones", "renewals", "surveys", "handoffs"],
    "analyst": ["reports", "subscriptions", "snapshots", "targets-sales", "attributions"],
}
WHO = {path: who for who, paths in SERVICE.items() for path in paths}


@pytest_asyncio.fixture(scope="module")
async def examples(people):
    """At least one row of everything in the demo workspace."""
    account = await new_account(people, "Isolation Ltd")
    a, b = await new_contact(people, account, "Iso A", "iso@iso.test"), await new_contact(people, account, "Iso B")
    await merge(people, account, a, b)
    await act(people, await staged(people, rows_csv("iso", 3, ()), source="iso"), "validate")
    async with AsyncSessionLocal() as s:
        db = await tenant_session(s)
        connector = (await db.execute(select(Connector.id).limit(1))).scalar_one()
        enqueue(db, connector, f"iso-{uuid.uuid4()}", "ref")
        await record_receipt(db, connector, f"iso-{uuid.uuid4()}", utc_now())
        db.add(ExternalInvoice(connector_id=connector, external_id="ISO-INVOICE", reference="iso-ref", revision=1, currency="USD", total=5, status="QUARANTINED"))
        await db.commit()
    await support_access.request("tonle", "iso@operator.test", "Isolation check of the screen")
    from tests.test_governance import grant
    await grant(people)
    from tests.sales import SIGNED, issued, new_deal, new_quote, quote_act
    await quote_act(people.manager, await new_quote(people, await new_deal(people, "Iso Quote"), "10"), "approve")
    await quote_act(people.seller, await issued(people, await new_deal(people, "Iso Sign")), "accept", **SIGNED)
    from tests.test_renewals import active, make_renewal
    from tests.test_support import late_case
    await make_renewal(people, (await active(people, "Iso Renew"))["id"])
    await late_case(people, "Iso Case")
    report = (await people.analyst.data("/reports"))[0]
    await people.analyst.make(f"/reports/{report['id']}/snapshot", 200)
    await people.steward.make("/holds", contact_id=a["id"], reason="Isolation", review_on=local_today().isoformat())


# The outsider administers another workspace; the steward there is needed for the M02 screens.
@pytest_asyncio.fixture(scope="module")
async def outsiders(people):
    from app.core import rbac
    from tests.conftest import OTHER, sign_in
    branch = (await people.outsider.data("/branches"))[0]
    out = {"admin": people.outsider}
    for key, role in (
        ("steward", rbac.STEWARD), ("seller", rbac.SELLER), ("marketer", rbac.MARKETER), ("agent", rbac.AGENT), ("analyst", rbac.ANALYST), ("manager", rbac.MANAGER),
    ):
        user = await people.outsider.make("/users", login_email=f"{key}@mekong.test", active=True, full_name=key, password="Welcome2026")
        await people.outsider.make("/memberships", user_id=user["id"], branch_id=branch["id"], role=role)
        c = await sign_in(f"{key}@mekong.test", "Welcome2026", OTHER)
        await c.post("/auth/change-password", {"current_password": "Welcome2026", "new_password": "Changed2026x"})
        out[key] = c
    return out


@pytest.mark.parametrize("path", RESOURCES + SALES + PRIVACY + list(WHO))
async def test_other_workspace_is_invisible(people, examples, outsiders, path):
    who = WHO.get(path) or ("steward" if path in ("accounts", "sites", "contacts", "channels", "merges", *PRIVACY) else "seller" if path in SALES else "admin")
    insider, outsider = getattr(people, who), outsiders[who]
    row = (await insider.data(f"/{path}?page_size=1"))[0]
    assert (await insider.get(f"/{path}/{row['id']}")).status_code == 200
    r = await outsider.get(f"/{path}/{row['id']}")
    assert r.status_code == 404
    error = r.json()["error"]
    assert error["details"] is None
    assert not [v for k, v in row.items() if isinstance(v, str) and len(v) > 5 and v in str({**error, "request_id": ""})]
    missing = (await outsider.get(f"/{path}/{uuid.uuid4()}")).json()["error"]
    assert {**missing, "request_id": 0} == {**error, "request_id": 0}
    theirs = {x["id"] for x in await outsider.data(f"/{path}?page_size=100")}
    assert row["id"] not in theirs
    if "row_version" in row and path not in ("import-rows", "outbox", "recipients", "renewals", "handoffs", "invoices", "support-grants"):
        assert (await outsider.patch(f"/{path}/{row['id']}", {"row_version": row["row_version"]})).status_code == 404


async def test_foreign_ids_cannot_be_referenced(people, outsiders):
    user = (await people.admin.data("/users?page_size=1"))[0]
    branch = (await people.outsider.data("/branches"))[0]
    r = await people.outsider.post("/memberships", {"user_id": user["id"], "branch_id": branch["id"], "role": "SALES_REPRESENTATIVE"})
    assert r.status_code == 422
    r = await outsiders["steward"].post("/accounts", {"legal_name": "Steal", "owner_id": people.seller.user_id, "province": "x"})
    assert r.status_code == 422


async def test_same_login_and_branch_code_may_exist_in_both(people):
    await people.outsider.make("/branches", branch_code="PP", city="Phnom Penh")
    await people.outsider.make("/users", login_email="seller@tonle.test", active=True, full_name="Namesake", password="Welcome2026")


async def test_queries_without_a_tenant_fail_closed(database):
    async with AsyncSessionLocal() as s:
        with pytest.raises(TenantContextError):
            await s.execute(select(User))
        s.add(Contact(full_name="x", preferred_language="en", account_id=uuid.uuid4()))
        with pytest.raises(TenantContextError):
            await s.flush()


async def test_joins_and_subqueries_are_filtered_too(db, people):
    ids = set((await db.execute(select(User.id))).scalars())
    async with AsyncSessionLocal() as s:
        other = await tenant_session(s, "mekong")
        stmt = select(User.id).where(User.id.in_(select(User.id)))
        assert not ids & set((await other.execute(stmt)).scalars())
        assert (await other.execute(select(Merge.id))).first() is None
        assert (await other.execute(select(OutboxEvent.id).join(Connector, Connector.id == OutboxEvent.connector_id))).first() is None


@pytest.mark.parametrize("model", [QuoteLink, RecoveryCode, JobFailure])
async def test_records_without_a_screen_are_kept_apart_too(db, people, model):
    values = {
        QuoteLink: lambda: {"quote_id": uuid.uuid4(), "token_hash": uuid.uuid4().hex, "expires_at": utc_now()},
        RecoveryCode: lambda: {"user_id": uuid.UUID(people.seller.user_id), "code_hash": uuid.uuid4().hex},
        JobFailure: lambda: {"job_name": "isolation", "failures": 1, "last_error": "x", "last_failed_at": utc_now(), "next_attempt_at": utc_now()},
    }[model]()
    if model is QuoteLink:
        values["quote_id"] = uuid.UUID((await people.seller.data("/quotes?page_size=1"))[0]["id"])
    row = model(**values)
    db.add(row)
    await db.flush()
    assert (await db.execute(select(model.id).where(model.id == row.id))).scalar_one()
    await db.commit()
    async with AsyncSessionLocal() as s:
        other = await tenant_session(s, "mekong")
        assert (await other.execute(select(model.id).where(model.id == row.id))).first() is None
