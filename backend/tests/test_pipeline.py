"""M04 acceptance: AC-037 to AC-048."""
import asyncio
import uuid
from decimal import Decimal

import pytest

from app.models.integration import OutboxEvent
from app.models.sales import Loss, Opportunity, Stage, StageEvent, Stakeholder
from app.services.pipeline import share
from tests.conftest import code, count
from tests.sales import CLOSE, customer, new_deal, pick

GONE = str(uuid.uuid4())


async def usd(people):
    t = next((t for t in await people.seller.data("/opportunities/forecast") if t["currency_code"] == "USD"), None)
    return Decimal(t["weighted_amount"]) if t else Decimal(0)


async def test_ac_037_and_046_weighted_forecast(people):
    start = await usd(people)
    deal = await new_deal(people, "Forecast Ltd")
    out = await people.seller.make(f"/opportunities/{deal['id']}/forecast", 200, row_version=deal["row_version"])
    assert out["weighted_amount"] == "540" and await usd(people) == start + 540
    assert out["row_version"] == deal["row_version"]
    lost = await people.seller.make("/losses", opportunity_id=deal["id"], reason="Price", competitor="Rival")
    after = await people.seller.make(f"/opportunities/{deal['id']}/forecast", 200)
    assert after["status"] == "LOST" and after["weighted_amount"] == "0" and after["loss"]["id"] == lost["id"]
    assert await usd(people) == start


async def test_currencies_are_not_added_together(people):
    before = await usd(people)
    deal = await new_deal(people, "Riel Ltd", amount="1000000", probability=50, currency_code="KHR")
    out = await people.seller.make(f"/opportunities/{deal['id']}/forecast", 200)
    assert {t["currency_code"] for t in out["totals"]} == {"USD", "KHR"} and await usd(people) == before


def test_shares_round_half_up():
    assert share(Decimal("0.0001"), 50) == Decimal("0.0001") and share(Decimal("450.55"), 33) == Decimal("148.6815")


async def test_ac_038_no_win_without_an_accepted_quote(people, db):
    """Quotations are Phase 3, so the accepting half of FR-038 is tested there."""
    deal, handoffs = await new_deal(people, "Win Ltd"), await count(db, OutboxEvent)
    r = await people.seller.post(f"/opportunities/{deal['id']}/win", {"row_version": deal["row_version"]})
    assert r.status_code == 409 and code(r) == "INVALID_STATE"
    assert (await people.seller.data(f"/opportunities/{deal['id']}"))["status"] == "OPEN"
    assert await count(db, OutboxEvent) == handoffs
    r = await people.seller.patch(f"/opportunities/{deal['id']}", {"status": "WON", "row_version": deal["row_version"]})
    assert r.status_code == 422


@pytest.mark.parametrize("path,model,missing,body", [
    ("opportunities", Opportunity, "account_id", {"contact_id": GONE, "owner_id": GONE, "stage_id": GONE, "amount": 1, "probability": 1, "close_date": CLOSE}),  # AC-039
    ("stages", Stage, "label", {"default_pct": 10}),  # AC-041
    ("losses", Loss, "opportunity_id", {"reason": "x", "competitor": "x"}),  # AC-045
    ("stakeholders", Stakeholder, "opportunity_id", {"contact_id": GONE, "influence": "USER"}),  # AC-047
])
async def test_ac_039_041_045_047_required_fields(people, db, path, model, missing, body):
    before = await count(db, model)
    for extra in ({}, {missing: "" if path == "stages" else GONE}):
        r = await people.seller.post(f"/{path}", {**body, **extra})
        assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == missing
    assert await count(db, model) == before


async def test_ac_040_empty_reason_keeps_the_deal_open(people, db):
    deal = await new_deal(people, "Reason Ltd")
    url, before = f"/opportunities/{deal['id']}/lose", await count(db, Loss)
    for body in ({}, {"reason": ""}, {"reason": "   "}):
        assert (await people.seller.post(url, {"row_version": deal["row_version"], **body})).status_code == 422
    assert (await people.seller.data(f"/opportunities/{deal['id']}"))["status"] == "OPEN" and await count(db, Loss) == before
    lost = await people.seller.make(url, 200, row_version=deal["row_version"], reason="No budget")
    assert lost["status"] == "LOST" and lost["loss"]["reason"] == "No budget"
    again = await people.seller.post(url, {"row_version": lost["row_version"], "reason": "x"})
    assert again.status_code == 409 and code(await people.seller.post("/losses", {"opportunity_id": deal["id"], "reason": "x", "competitor": "x"})) == "INVALID_STATE"
    assert (await people.seller.patch(f"/opportunities/{deal['id']}", {"amount": "1", "row_version": lost["row_version"]})).status_code == 409


async def test_two_losses_at_once_record_one(people, db):
    deal = await new_deal(people, "Race Ltd")
    rs = await asyncio.gather(*(people.seller.post(f"/opportunities/{deal['id']}/lose", {"row_version": deal["row_version"], "reason": f"r{i}"}) for i in range(3)))
    assert sorted(r.status_code for r in rs) == [200, 409, 409]
    assert await count(db, Loss, Loss.opportunity_id == uuid.UUID(deal["id"])) == 1


async def test_ac_042_probability_bounds(people, db):
    before = await count(db, Stage)
    for pct in (101, -1):
        assert (await people.seller.post("/stages", {"label": f"Bad {pct}", "default_pct": pct})).status_code == 422
    assert await count(db, Stage) == before
    stage = await people.seller.make("/stages", label="Certain", default_pct=100)
    assert (await people.seller.patch(f"/stages/{stage['id']}", {"default_pct": 101, "row_version": stage["row_version"]})).status_code == 422
    assert code(await people.seller.post("/stages", {"label": "Certain", "default_pct": 1})) == "DUPLICATE_STAGE"
    deal = await new_deal(people, "Bounds Ltd")
    assert (await people.seller.patch(f"/opportunities/{deal['id']}", {"probability": 101, "row_version": deal["row_version"]})).status_code == 422


async def test_ac_043_044_two_changes_two_ordered_events(people, db):
    deal = await new_deal(people, "Moves Ltd", stage="Discovery", probability=20)
    for label, pct in (("Proposal", 60), ("Negotiation", 80)):
        stage = await pick(people, "stages", label=label)
        r = await people.seller.patch(f"/opportunities/{deal['id']}", {"stage_id": stage["id"], "row_version": deal["row_version"]})
        assert r.status_code == 200, r.text
        deal = r.json()["data"]
        assert deal["probability"] == pct and deal["stage_label"] == label
    r = await people.seller.patch(f"/opportunities/{deal['id']}", {"stage_id": deal["stage_id"], "amount": "901", "row_version": deal["row_version"]})
    assert r.status_code == 200
    events = await people.seller.data(f"/stage-events?filter=opportunity_id:{deal['id']}&sort=entered")
    assert [e["stage_label"] for e in events] == ["Proposal", "Negotiation"] and events[0]["entered"] < events[1]["entered"]
    r = await people.seller_sr.get(f"/stage-events/{events[0]['id']}")
    assert r.status_code == 404 and deal["id"] not in r.text
    assert await people.seller_sr.data(f"/stage-events?filter=opportunity_id:{deal['id']}") == []
    assert (await people.seller.post("/stage-events", {})).status_code == 405
    # A stale edit moves nothing and appends nothing.
    r = await people.seller.patch(f"/opportunities/{deal['id']}", {"stage_id": events[0]["stage_id"], "row_version": 1})
    assert r.status_code == 409 and await count(db, StageEvent, StageEvent.opportunity_id == uuid.UUID(deal["id"])) == 2


async def test_ac_048_identical_links_make_one_relationship(people, db):
    deal = await new_deal(people, "Links Ltd")
    body = {"opportunity_id": deal["id"], "contact_id": deal["contact_id"], "influence": "APPROVER"}
    await people.seller.make("/stakeholders", **body)
    r = await people.seller.post("/stakeholders", body)
    assert r.status_code == 409 and code(r) == "DUPLICATE_STAKEHOLDER"
    assert await count(db, Stakeholder, Stakeholder.opportunity_id == uuid.UUID(deal["id"])) == 1


async def test_references_must_belong_together(people):
    deal = await new_deal(people, "Together Ltd")
    _, other = await customer(people, "Apart Ltd")
    r = await people.seller.patch(f"/opportunities/{deal['id']}", {"contact_id": other["id"], "row_version": deal["row_version"]})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "contact_id"
    r = await people.seller.patch(f"/opportunities/{deal['id']}", {"owner_id": people.seller_sr.user_id, "row_version": deal["row_version"]})
    assert r.status_code == 422 and code(r) == "INELIGIBLE_OWNER"
    assert (await people.seller_sr.post(f"/opportunities/{deal['id']}/lose", {"row_version": 1, "reason": "x"})).status_code == 404
