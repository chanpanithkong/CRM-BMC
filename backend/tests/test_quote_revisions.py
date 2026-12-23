"""M06 acceptance: AC-069 to AC-072, the winning half of AC-038, and the customer's copy (FR-060)."""
import asyncio
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models.integration import OutboxEvent
from app.models.quotes import Acceptance
from app.services.numbering import local_today
from tests.conftest import code, count
from tests.sales import EXPIRES, SIGNED, issued, new_deal, new_quote, quote_act, refuse


async def test_ac_069_071_out_of_scope_is_404(people):
    q = await new_quote(people, await new_deal(people, "Scope Ltd"), "10")
    a = (await quote_act(people.manager, q, "approve"))["approvals"][0]
    await quote_act(people.seller, q, "issue")
    signed = (await quote_act(people.seller, q, "accept", **SIGNED))["acceptance"]
    for path in (f"/approvals/{a['id']}", f"/acceptances/{signed['id']}", f"/quotes/{q['id']}", f"/quote-lines/{q['lines'][0]['id']}"):
        assert (await people.seller.get(path)).status_code == 200
        r = await people.seller_sr.get(path)
        assert r.status_code == 404 and "Sok" not in r.text and q["doc_no"] not in r.text
    assert (await people.agent.get(f"/quotes/{q['id']}")).status_code == 200


@pytest.mark.parametrize("change", ["price", "discount", "expiry", "line", "remove"])
async def test_ac_070_new_terms_need_a_new_approval(people, change):
    q = await new_quote(people, await new_deal(people, "Terms Ltd"), "10", lines=(("500", 2), ("100", 1)))
    q = await quote_act(people.manager, q, "approve")
    line = q["lines"][0]
    if change == "price":
        r = await people.seller.patch(f"/quote-lines/{line['id']}", {"unit_price": "499", "row_version": line["row_version"]})
    elif change == "line":
        r = await people.seller.post("/quote-lines", {"parent_id": q["id"], "product_id": line["product_id"], "quantity": 1, "unit_price": "0"})
    elif change == "remove":
        r = await people.seller.post(f"/quote-lines/{line['id']}/remove", {"row_version": line["row_version"]})
    else:
        values = {"discount": {"discount_pct": "11"}, "expiry": {"expires": (local_today() + timedelta(days=60)).isoformat()}}[change]
        r = await people.seller.patch(f"/quotes/{q['id']}", {**values, "row_version": q["row_version"]})
    assert r.status_code in (200, 201), r.text
    after = await people.seller.data(f"/quotes/{q['id']}")
    assert after["status"] == "DRAFT" and len(after["approvals"]) == 1
    assert await refuse(people.seller, q, "issue") == "APPROVAL_REQUIRED"
    assert (await quote_act(people.manager, q, "approve"))["status"] == "APPROVED"


async def test_notes_do_not_cancel_an_approval(people):
    q = await quote_act(people.manager, await new_quote(people, await new_deal(people, "Notes Ltd"), "10"), "approve")
    r = await people.seller.patch(f"/quotes/{q['id']}", {"notes": "call first", "row_version": q["row_version"]})
    assert r.json()["data"]["status"] == "APPROVED"


async def test_finished_quotes_leave_the_work_lists(people):
    deal = await new_deal(people, "Lists Ltd")
    draft, offer = await new_quote(people, deal, "10"), await issued(people, deal)

    async def listed(name):
        return {x["id"] for x in await people.manager.data(f"/quotes?filter={name}:true&filter=opportunity_id:{deal['id']}")}

    assert await listed("needs_approval") == set()  # the newer revision was issued, so the draft cannot be
    assert await listed("awaiting_answer") == {offer["id"]}
    assert (await people.seller.data(f"/quotes/{draft['id']}"))["is_current"] is False
    await quote_act(people.seller, offer, "accept", **SIGNED)
    assert await listed("awaiting_answer") == set()


async def test_ac_072_one_signature_per_revision(people, db):
    q = await issued(people, await new_deal(people, "Sign Ltd"))
    body, url = {**SIGNED, "row_version": q["row_version"]}, f"/quotes/{q['id']}/accept"
    first = await people.seller.make(url, 200, **body)
    assert first["acceptance"]["evidence_ref"] == "PO-77" and first["acceptance"]["revision"] == 1
    again = await people.seller.make(url, 200, **body)
    assert again["acceptance"]["id"] == first["acceptance"]["id"]
    assert code(await people.seller.post(url, {**body, "evidence_ref": "PO-78"})) == "INVALID_STATE"
    assert await count(db, Acceptance, Acceptance.quote_id == uuid.UUID(q["id"])) == 1


async def test_simultaneous_acceptance_signs_once(people, db):
    q = await issued(people, await new_deal(people, "Double Ltd"))
    rs = await asyncio.gather(*(people.seller.post(f"/quotes/{q['id']}/accept", {**SIGNED, "row_version": q["row_version"]}) for _ in range(4)))
    assert {r.status_code for r in rs} <= {200, 409} and 200 in {r.status_code for r in rs}
    assert await count(db, Acceptance, Acceptance.quote_id == uuid.UUID(q["id"])) == 1


async def test_ac_038_only_the_current_acceptance_wins(people, db):
    deal = await new_deal(people, "Winner Ltd")
    one = await quote_act(people.seller, await issued(people, deal), "accept", **SIGNED)
    two = await quote_act(people.seller, one, "revise", 201, expires=EXPIRES)
    assert (one["doc_no"][-3:], two["doc_no"][-3:], one["doc_no"][:-3] == two["doc_no"][:-3]) == ("R01", "R02", True)
    assert two["total"] == one["total"] and two["status"] == "DRAFT"
    await quote_act(people.seller, two, "issue")  # the accepted revision is now superseded
    sent = await count(db, OutboxEvent)
    version = (await people.seller.data(f"/opportunities/{deal['id']}"))["row_version"]
    r = await people.seller.post(f"/opportunities/{deal['id']}/win", {"row_version": version})
    assert r.status_code == 409 and await count(db, OutboxEvent) == sent
    assert (await people.seller.data(f"/opportunities/{deal['id']}"))["status"] == "OPEN"
    await quote_act(people.seller, two, "accept", **SIGNED)
    won = await people.seller.make(f"/opportunities/{deal['id']}/win", 200, row_version=version)
    assert won["status"] == "WON" and won["weighted_amount"] == "0"
    events = (await db.execute(select(OutboxEvent).where(OutboxEvent.event_key == f"deal.won:{deal['id']}"))).scalars().all()
    assert len(events) == 1 and events[0].payload_ref == f"quotes/{two['id']}/revisions/2/USD"
    assert (await people.seller.post("/quotes", {"opportunity_id": deal["id"], "expires": EXPIRES, "discount_pct": 0, "tax_label": "VAT"})).status_code == 409


async def test_a_draft_does_not_replace_the_offer_but_a_newer_issue_does(people):
    deal = await new_deal(people, "Stale Ltd")
    one = await issued(people, deal)
    two = await quote_act(people.seller, one, "revise", 201, expires=EXPIRES)
    three = await quote_act(people.seller, one, "revise", 201, expires=EXPIRES)
    await quote_act(people.seller, three, "issue")
    assert await refuse(people.seller, one, "accept", **SIGNED) == "STALE_REVISION"
    assert await refuse(people.seller, two, "issue") == "STALE_REVISION"
    assert (await quote_act(people.seller, three, "decline", reason="Price"))["status"] == "DECLINED"
    assert await refuse(people.seller, three, "accept", **SIGNED) == "INVALID_STATE"


async def test_issued_terms_are_final(people):
    q = await issued(people, await new_deal(people, "Final Ltd"))
    line = q["lines"][0]
    rs = [
        await people.seller.patch(f"/quotes/{q['id']}", {"discount_pct": "1", "row_version": q["row_version"]}),
        await people.seller.patch(f"/quote-lines/{line['id']}", {"quantity": 9, "row_version": line["row_version"]}),
        await people.seller.post(f"/quote-lines/{line['id']}/remove", {"row_version": line["row_version"]}),
        await people.seller.post(f"/quotes/{q['id']}/calculate", {"row_version": q["row_version"]}),
        await people.seller.post(f"/quotes/{q['id']}/issue", {"row_version": q["row_version"]}),
    ]
    assert [code(r) for r in rs] == ["INVALID_STATE"] * 5
    assert await refuse(people.seller, await new_quote(people, await new_deal(people, "Bare Ltd"), lines=()), "issue") == "INVALID_STATE"


async def test_a_new_tax_rate_reopens_an_approved_quote(people):
    label = f"Levy {uuid.uuid4().hex[:4]}"
    await people.admin.make("/tax-codes", label=label, percent="10", effective=(local_today() - timedelta(days=5)).isoformat())
    q = await quote_act(people.manager, await new_quote(people, await new_deal(people, "Tax Ltd"), "10", tax=label), "approve")
    await people.admin.make("/tax-codes", label=label, percent="12", effective=local_today().isoformat())
    assert await refuse(people.seller, q, "issue") == "INVALID_STATE"
    out = await quote_act(people.seller, q, "calculate")
    assert out["status"] == "DRAFT" and out["tax"] == "108"


async def test_fr_060_the_offer_holds_nothing_internal(people):
    deal = await new_deal(people, "Offer Ltd")
    await people.seller.make("/notes", contact_id=deal["contact_id"], body="Morning sessions", visibility="EXTERNAL")
    await people.seller.make("/notes", contact_id=deal["contact_id"], body="SECRET margin", visibility="INTERNAL")
    q = await new_quote(people, deal, "10")
    await people.seller.patch(f"/quotes/{q['id']}", {"notes": "SECRET plan", "row_version": q["row_version"]})
    assert await refuse(people.seller, await quote_act(people.manager, q, "approve"), "decline") == "INVALID_STATE"
    assert (await people.seller.get(f"/quotes/{q['id']}/offer")).status_code == 409  # not issued yet
    await quote_act(people.seller, q, "issue")
    r = await people.seller.get(f"/quotes/{q['id']}/offer")
    data = r.json()["data"]
    assert data["remarks"] == ["Morning sessions"] and "SECRET" not in r.text and "list_price" not in r.text and "effective_discount" not in r.text
    assert (data["total"], data["khr"], data["lines"][0]["amount"]) == ("990", "4059000", "1000")
    assert (await people.seller_sr.get(f"/quotes/{q['id']}/offer")).status_code == 404


async def test_branch_limit_is_configurable(people):
    b = next(b for b in await people.admin.data("/branches") if b["branch_code"] == "PP")
    r = await people.admin.patch(f"/branches/{b['id']}", {"discount_limit_pct": "15", "row_version": b["row_version"]})
    try:
        assert (await issued(people, await new_deal(people, "Limit Ltd"), discount="12"))["status"] == "ISSUED"
    finally:
        await people.admin.patch(f"/branches/{b['id']}", {"discount_limit_pct": "5", "row_version": r.json()["data"]["row_version"]})
    assert (await people.admin.patch(f"/branches/{b['id']}", {"discount_limit_pct": "101", "row_version": 1})).status_code == 422
