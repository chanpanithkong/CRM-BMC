"""The page tests of the website run on answers recorded here. This test fails when the API no longer sends what they rely on.

RECORD_ANSWERS=1 pytest tests/test_page_answers.py   writes frontend/tests/answers.json again
"""
import json
import os
from datetime import timedelta
from pathlib import Path
from typing import Any

from app.models.base import utc_now
from tests.conftest import upload
from tests.sales import new_deal, new_quote, quote_act, refuse
from tests.test_accounts import merge, new_account, new_contact
from tests.test_exchange import call
from tests.test_invoices import report as invoice_report, won
from tests.test_renewals import active, make_renewal
from tests.test_support import late_case
from tests.test_support_access import asked

FILE = Path(__file__).parents[2] / "frontend" / "tests" / "answers.json"
LISTS = (
    "acceptances access-events accounts agreements approvals attributions audit-events branches calls campaigns cases channels connectors contacts conversions "
    "escalations exports handoffs holds import-rows imports invoices jobs leads losses meetings memberships merges milestones notes opportunities outbox preferences "
    "privacy-requests products proofs qualifications queues quote-lines quotes rate-cards receipts recipients reminders renewals replies reports responses "
    "retention-rules routing-rules segments sites snapshots sources stage-events stages stakeholders subscriptions support-grants surveys targets targets-sales tasks "
    "tax-codes templates tenants users withdrawals"
).split()
OTHERS = ("auth/me", "auth/sessions", "dashboard/summary", "notifications", "opportunities/forecast", "agreements/queues", "quotes/tax-codes")
CSV = "source_key,account_name,full_name,preferred_language,email,phone,country,province,owner_email\nk1,Page Ltd,Page Person,en,page@person.test,,KH,Kep,\nk2,,No Account,en,no@account.test,,KH,Kep,\n"


async def scenario(people, http, db) -> None:
    """One of everything the demo data does not hold."""
    row, secret, deal, quote = await won(people, db, "Pages Ltd")
    assert (await call(http, row, secret, invoice_report(deal, quote, total="1.00"))).status_code < 300
    await make_renewal(people, (await active(people, "Pages Renewal"))["id"])
    await late_case(people, "Pages Case")
    account = await new_account(people, "Pages Merge")
    kept = await new_contact(people, account, "Kept")
    await merge(people, account, kept, await new_contact(people, account, "Folded"))
    waiting = await new_quote(people, await new_deal(people, "Pages Discount"), discount="30")
    assert await refuse(people.seller, waiting, "issue")
    await quote_act(people.manager, waiting, "approve", decision="APPROVED")
    stored = await upload(people.admin, CSV)
    imp = await people.admin.make("/imports", file_key=stored["file_key"], digest=stored["digest"], source="pages", expected={"rows": 5})
    await people.admin.make(f"/imports/{imp['id']}/validate", 200, row_version=imp["row_version"])
    await people.steward.make("/holds", contact_id=kept["id"], reason="Dispute", review_on="2099-01-01")
    report = (await people.analyst.data("/reports"))[0]
    await people.analyst.make(f"/reports/{report['id']}/snapshot", 200)
    await asked(people)
    now = utc_now()
    window = {"window_from": now - timedelta(days=9), "window_to": now, "expires_at": now + timedelta(days=1)}
    await people.admin.make("/exports", requester_id=people.auditor.user_id, purpose="Yearly review", **{k: v.isoformat() for k, v in window.items()})


async def record(people) -> dict[str, Any]:
    out: dict[str, Any] = {}
    callers = (people.manager, people.admin, people.steward, people.marketer, people.agent, people.seller, people.analyst, people.auditor)

    async def keep(who, path, method="GET"):
        r = await who.send(method, path, **({"json": {}} if method == "POST" else {}))
        if r.status_code < 300:
            out[path.split("?")[0]] = r.json()
        return r.status_code < 300 and r.json()["data"]

    for name in (*LISTS, *OTHERS):
        for who in callers:  # the first role with something to show
            if rows := await keep(who, f"/{name}" + ("?page_size=10" if name in LISTS else "")):
                break
        if isinstance(rows, list) and name in LISTS:
            for row in rows[:2]:
                await keep(who, f"/{name}/{row['id']}")
    for path, who, method in (("accounts/{}/timeline", people.manager, "GET"), ("segments/{}/preview", people.marketer, "GET"), ("reports/{}/run", people.analyst, "POST")):
        name, _, rest = path.partition("/{}")
        for row in out[f"/{name}"]["data"][:2]:
            await keep(who, f"/{name}/{row['id']}{rest}", method)
    return out


def shape(answer: Any) -> Any:
    """The names of the fields, one level into lists and objects."""
    data = answer["data"]
    first = data[0] if isinstance(data, list) and data else data
    return sorted(first) if isinstance(first, dict) else type(first).__name__


async def test_the_recorded_answers_still_hold(people, http, db):
    await scenario(people, http, db)
    now = await record(people)
    if os.environ.get("RECORD_ANSWERS"):
        FILE.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    old = json.loads(FILE.read_text(encoding="utf-8"))
    assert not [name for name in LISTS if name != "jobs" and not now[f"/{name}"]["data"]]
    gone = {name: set(shape(old[f"/{name}"])) - set(shape(now[f"/{name}"])) for name in (*LISTS, "auth/me", "dashboard/summary") if old[f"/{name}"]["data"]}
    assert not {k: v for k, v in gone.items() if v}, "The API stopped sending these. Change the pages, then record again."
