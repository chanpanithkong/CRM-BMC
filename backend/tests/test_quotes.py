"""M06 acceptance: AC-061 to AC-068."""
import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import update

from app.core import rbac
from app.models.quotes import Acceptance, Approval, Product, Quote, QuoteLine
from app.services import quotes as pricing
from app.services.numbering import local_today
from tests.conftest import code, count, new_member, sign_in
from tests.sales import EXPIRES, SIGNED, issued, new_deal, new_quote, product, quote_act as act, refuse

GONE = str(uuid.uuid4())


async def test_ac_061_discount_before_tax(people):
    q = await new_quote(people, await new_deal(people, "Calc Ltd"), "10")
    assert (q["subtotal"], q["net"], q["tax"], q["total"], q["khr"]) == ("1000", "900", "90", "990", "4059000")
    same = await act(people.seller, q, "calculate")
    assert same["row_version"] == q["row_version"] and same["total"] == "990"
    r = await people.seller.post("/quotes", {"opportunity_id": q["opportunity_id"], "expires": EXPIRES, "discount_pct": 0, "tax_label": "VAT", "total": 1})
    assert r.status_code == 422  # totals come from the server only


def test_rounding_half_up_per_step():
    a = pricing.amounts([(1, Decimal("0.05"))], Decimal(10), Decimal(10), "USD")
    assert a["net"] == Decimal("0.05") and a["tax"] == Decimal("0.01") and a["total"] == Decimal("0.06")  # 0.045 and 0.005 round up
    k = pricing.amounts([(3, Decimal("333.5"))], Decimal(0), Decimal(10), "KHR")
    assert (k["net"], k["tax"], k["total"]) == (Decimal(1001), Decimal(100), Decimal(1101))


async def test_ac_062_independent_approval_above_the_limit(people, db):
    q = await new_quote(people, await new_deal(people, "Approve Ltd"), "10")
    assert q["needs_approval"] and q["discount_limit_pct"] == "5"
    assert await refuse(people.seller, q, "issue") == "APPROVAL_REQUIRED"
    assert (await people.seller.post(f"/quotes/{q['id']}/approve", {"row_version": q["row_version"]})).status_code == 403
    assert q["id"] in {x["id"] for x in await people.manager.data("/quotes?filter=needs_approval:true&page_size=100")}
    ok = await act(people.manager, q, "approve")
    assert ok["status"] == "APPROVED" and [a["decision"] for a in ok["approvals"]] == ["APPROVED"]
    assert (await act(people.seller, q, "issue"))["status"] == "ISSUED"
    assert await count(db, Approval, Approval.quote_id == uuid.UUID(q["id"])) == 1


async def test_a_manager_cannot_approve_terms_they_wrote(people):
    deal = await new_deal(people, "Self Ltd")
    own = await new_quote(people, deal, "10", by=people.manager)
    assert await refuse(people.manager, own, "approve") == "SELF_APPROVAL"
    helped = await new_quote(people, await new_deal(people, "Helped Ltd"), "8")
    v = (await people.manager.data(f"/quotes/{helped['id']}"))["row_version"]
    await people.manager.patch(f"/quotes/{helped['id']}", {"discount_pct": "20", "row_version": v})
    v = (await people.seller.data(f"/quotes/{helped['id']}"))["row_version"]
    await people.seller.patch(f"/quotes/{helped['id']}", {"discount_pct": "19", "row_version": v})
    assert await refuse(people.manager, helped, "approve") == "SELF_APPROVAL"  # still an author
    await new_member(people, "second.manager@tonle.test", rbac.MANAGER)
    second = await sign_in("second.manager@tonle.test", "Welcome2026")
    await second.post("/auth/change-password", {"current_password": "Welcome2026", "new_password": "Changed2026x"})
    assert (await act(second, helped, "approve"))["status"] == "APPROVED"


async def test_within_the_limit_no_reviewer_is_needed(people, db):
    q = await issued(people, await new_deal(people, "Small Ltd"), discount="5")
    assert q["status"] == "ISSUED" and q["exchange_rate"] == "4100" and not q["approvals"]
    steps = [h["action"] for h in await people.seller.data(f"/quotes/{q['id']}/history")]
    assert steps[:2] == ["issue", "approve"]


async def test_cutting_the_line_price_counts_as_discount(people):
    q = await new_quote(people, await new_deal(people, "Cut Ltd"))
    line = q["lines"][0]
    r = await people.seller.patch(f"/quote-lines/{line['id']}", {"unit_price": "400", "row_version": line["row_version"]})
    assert r.status_code == 200, r.text
    q = await people.seller.data(f"/quotes/{q['id']}")
    assert q["effective_discount_pct"] == "20" and q["net"] == "800"
    assert await refuse(people.seller, q, "issue") == "APPROVAL_REQUIRED"
    p = await people.seller.data(f"/products/{line['product_id']}")
    assert code(await people.seller.patch(f"/products/{p['id']}", {"unit_price": "400", "row_version": p["row_version"]})) == "PRICE_CHANGE_DENIED"


def test_overpriced_lines_do_not_hide_a_discount():
    assert pricing.effective_discount([(1, Decimal(50), Decimal(100)), (1, Decimal(150), Decimal(100))], Decimal(0)) == Decimal(25)


async def test_rejection_needs_a_reason_and_keeps_the_draft(people):
    q = await new_quote(people, await new_deal(people, "Reject Ltd"), "30")
    url, v = f"/quotes/{q['id']}/approve", q["row_version"]
    assert (await people.manager.post(url, {"row_version": v, "decision": "REJECTED"})).status_code == 422
    out = await people.manager.make(url, 200, row_version=v, decision="REJECTED", reason="Too low")
    assert out["status"] == "DRAFT" and out["approvals"][0]["reason"] == "Too low"
    note = (await people.seller.data("/notifications"))["items"][0]
    assert note["title"] == "Quote not approved" and q["doc_no"] in note["message"]


@pytest.mark.parametrize("path,model,missing,body", [
    ("quotes", Quote, "opportunity_id", {"expires": EXPIRES, "discount_pct": 0, "tax_label": "VAT"}),  # AC-063
    ("products", Product, "sku", {"label": "x", "unit_price": 1, "currency": "USD"}),  # AC-065
    ("quote-lines", QuoteLine, "product_id", {"parent_id": None, "quantity": 1, "unit_price": 1}),  # AC-067
])
async def test_ac_063_065_067_required_fields(people, db, path, model, missing, body):
    if "parent_id" in body:
        body = {**body, "parent_id": (await new_quote(people, await new_deal(people, "Req Ltd"), lines=()))["id"]}
    before = await count(db, model)
    for extra in ({}, {missing: "" if path == "products" else GONE}):
        r = await people.seller.post(f"/{path}", {**body, **extra})
        assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == missing
    assert await count(db, model) == before


async def test_ac_064_no_acceptance_after_expiry(people, db):
    q = await issued(people, await new_deal(people, "Late Ltd"))
    today = local_today()
    await db.execute(update(Quote).where(Quote.id == uuid.UUID(q["id"])).values(expires=today - timedelta(days=1)))
    await db.commit()
    assert await refuse(people.seller, q, "accept", **SIGNED) == "QUOTE_EXPIRED"
    assert await pricing.expire(db) >= 1
    await db.commit()
    assert (await people.seller.data(f"/quotes/{q['id']}"))["status"] == "EXPIRED"
    assert await refuse(people.seller, q, "accept", **SIGNED) == "QUOTE_EXPIRED"
    assert await count(db, Acceptance, Acceptance.quote_id == uuid.UUID(q["id"])) == 0
    last_day = await issued(people, await new_deal(people, "On time Ltd"))
    await db.execute(update(Quote).where(Quote.id == uuid.UUID(last_day["id"])).values(expires=today))
    await db.commit()
    assert (await act(people.seller, last_day, "accept", **SIGNED))["status"] == "ACCEPTED"


async def test_ac_066_issued_price_survives_a_product_edit(people):
    q = await issued(people, await new_deal(people, "Price Ltd"))
    p = await people.manager.data(f"/products/{q['lines'][0]['product_id']}")
    assert (await people.manager.patch(f"/products/{p['id']}", {"unit_price": "550", "label": "New", "row_version": p["row_version"]})).status_code == 200
    line = (await people.seller.data(f"/quotes/{q['id']}"))["lines"][0]
    assert (line["unit_price"], line["label"]) == ("500", "Course")


async def test_ac_068_whole_positive_quantities(people, db):
    q = await new_quote(people, await new_deal(people, "Half Ltd"), lines=())
    p, before = await product(people), await count(db, QuoteLine)
    for bad in (1.5, "1.5", 0, -1):
        r = await people.seller.post("/quote-lines", {"parent_id": q["id"], "product_id": p["id"], "quantity": bad, "unit_price": 1})
        assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "quantity"
    assert await count(db, QuoteLine) == before
    riel = await product(people, "4000", "KHR")
    r = await people.seller.post("/quote-lines", {"parent_id": q["id"], "product_id": riel["id"], "quantity": 1, "unit_price": 1})
    assert r.status_code == 422 and "USD" in r.text
