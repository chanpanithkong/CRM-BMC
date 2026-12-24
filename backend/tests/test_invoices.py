"""Appendix F: invoices of the billing system against the accepted revision."""
import uuid

from sqlalchemy import select, update

from app.models.base import utc_now
from app.models.integration import OutboxEvent, Receipt
from app.models.platform import Notification
from app.models.quotes import ExternalInvoice
from app.models.sales import Opportunity
from tests.conftest import code, count
from tests.sales import SIGNED, issued, new_deal, quote_act
from tests.test_exchange import call, connect


async def won(people, db, name):
    """A billing connector and a won deal it was told about."""
    row, secret = await connect(people, "BILLING")
    deal = await new_deal(people, name)
    quote = await issued(people, deal)
    quote = (await quote_act(people.seller, quote, "accept", **SIGNED))
    fresh = await people.seller.data(f"/opportunities/{deal['id']}")
    assert (await people.seller.post(f"/opportunities/{deal['id']}/win", {"row_version": fresh["row_version"]})).status_code == 200
    # Every connector was told; only the one of this test matters here.
    await db.execute(update(OutboxEvent).values(delivered_at=utc_now()), execution_options={"synchronize_session": False})
    await db.commit()
    return row, secret, deal, await people.seller.data(f"/quotes/{quote['id']}")


def report(deal, quote, number="INV-1", **changes):
    invoice = {"id": number, "revision": quote["revision"], "currency": quote["currency_code"], "total": quote["total"], **changes}
    return {"event_id": uuid.uuid4().hex, "type": "invoiced", "reference": f"deal.won:{deal['id']}", "invoice": invoice}


async def one(people, number):
    return next(i for i in await people.manager.data("/invoices?page_size=100") if i["external_id"] == number)


async def test_an_invoice_that_fits_is_matched_once(people, http, db):
    row, secret, deal, quote = await won(people, db, "Fits Ltd")
    body = report(deal, quote, "F-1")
    assert (await call(http, row, secret, body)).json()["data"]["recorded"] is True
    assert (await call(http, row, secret, body)).json()["data"]["recorded"] is False
    assert (await call(http, row, secret, {**body, "event_id": "again"})).json()["data"]["recorded"] is False
    seen = await one(people, "F-1")
    assert (seen["status"], seen["problems"], seen["quote_no"], seen["opportunity_no"]) == ("MATCHED", [], quote["doc_no"], deal["doc_no"])
    assert await count(db, ExternalInvoice, ExternalInvoice.external_id == "F-1") == 1
    assert await count(db, Receipt, Receipt.event_key == f"deal.won:{deal['id']}") == 1  # an invoice confirms the event as well
    assert await count(db, Notification, Notification.href == f"/invoices?open={seen['id']}") == 0
    refused = await people.manager.post(f"/invoices/{seen['id']}/resolve", {"row_version": seen["row_version"], "resolution": "fine"})
    assert code(refused) == "INVALID_STATE"


async def test_a_mismatch_waits_for_the_manager(people, http, db):
    row, secret, deal, quote = await won(people, db, "Differs Ltd")
    await call(http, row, secret, report(deal, quote, "D-1", total="1.00", revision=9, currency="KHR" if quote["currency_code"] == "USD" else "USD"))
    seen = await one(people, "D-1")
    assert seen["status"] == "QUARANTINED" and seen["problems"] == ["WRONG_REVISION", "WRONG_CURRENCY", "WRONG_TOTAL"]
    assert await count(db, Notification, Notification.href == f"/invoices?open={seen['id']}") >= 1
    path, body = f"/invoices/{seen['id']}/resolve", {"row_version": seen["row_version"], "resolution": "Billing corrects it"}
    assert (await people.seller.post(path, body)).status_code == 403
    assert (await people.manager.post(path, {**body, "resolution": " "})).status_code == 422
    done = await people.manager.post(path, body)
    assert done.status_code == 200 and (done.json()["data"]["status"], done.json()["data"]["resolution"]) == ("RESOLVED", "Billing corrects it")
    assert done.json()["data"]["resolved_by_name"]
    # the corrected invoice is compared again; one that changes after it had matched goes to the manager
    await call(http, row, secret, report(deal, quote, "D-1"))
    again = await one(people, "D-1")
    assert (again["status"], again["problems"], again["resolution"]) == ("MATCHED", [], None)
    await call(http, row, secret, report(deal, quote, "D-1", total="2.00"))
    assert (await one(people, "D-1"))["problems"] == ["WRONG_TOTAL", "CHANGED"]
    assert [h["action"] for h in await people.manager.data(f"/invoices/{seen['id']}/history")] == ["invoice_reported", "invoice_reported", "resolve", "invoice_reported"]


async def test_a_second_invoice_for_the_same_quote_is_held(people, http, db):
    row, secret, deal, quote = await won(people, db, "Twice Ltd")
    for number in ("T-1", "T-2"):
        await call(http, row, secret, report(deal, quote, number))
    assert (await one(people, "T-1"))["status"] == "MATCHED"
    assert (await one(people, "T-2"))["problems"] == ["SECOND_INVOICE"]


async def test_an_unknown_deal_is_kept_not_refused(people, http, db):
    row, secret, deal, quote = await won(people, db, "Nobody Ltd")
    r = await call(http, row, secret, {**report(deal, quote, "U-1"), "reference": "deal.won:other"})
    assert r.status_code == 200
    seen = await one(people, "U-1")
    assert seen["problems"] == ["UNKNOWN_DEAL"] and seen["opportunity_no"] is None
    assert "U-1" not in [i["external_id"] for i in await people.seller.data("/invoices?page_size=100")]
    assert (await people.seller_sr.get(f"/invoices/{seen['id']}")).status_code == 404


async def test_who_may_report_and_read(people, http, db):
    row, secret, deal, quote = await won(people, db, "Rules Ltd")
    before = await count(db, ExternalInvoice)
    body = report(deal, quote, "R-1")
    for bad in ({**body, "invoice": None}, {**body, "type": "acknowledged"}, {**body, "invoice": {**body["invoice"], "total": "-1"}}, {**body, "invoice": {**body["invoice"], "card": "4111"}}):
        assert code(await call(http, row, secret, bad)) == "ERR_VALIDATION_FAILED"
    messages, key = await connect(people, "MESSAGES")
    assert code(await call(http, messages, key, body)) == "WRONG_PURPOSE"
    assert await count(db, ExternalInvoice) == before
    assert (await people.admin.get("/invoices")).status_code == 403
    # the deal itself is untouched: revenue belongs to the accounting service
    await call(http, row, secret, body)
    assert (await db.execute(select(Opportunity.status).where(Opportunity.id == uuid.UUID(deal["id"])))).scalar_one() == "WON"
    assert "R-1" in [i["external_id"] for i in await people.seller.data("/invoices?page_size=100")]
