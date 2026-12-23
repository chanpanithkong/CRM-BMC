"""M03 acceptance: AC-025 to AC-036."""
import asyncio
import uuid

import pytest

from app.core import rbac
from app.models.sales import Conversion, Lead, Opportunity, Qualification, RoutingRule, Source
from tests.conftest import code, count, new_member
from tests.sales import CLOSE, customer, new_lead, pick, qualified

GONE = str(uuid.uuid4())


def field(r):
    return [d["field"] for d in r.json()["error"]["details"]]


async def convert(people, lead, **extra):
    stage = await pick(people, "stages", label="Proposal")
    return await people.seller.post(f"/leads/{lead['id']}/convert", {"row_version": lead["row_version"], "stage_id": stage["id"], "close_date": CLOSE, **extra})


async def test_ac_025_two_concurrent_conversions_give_one_deal(people, db):
    _, contact = await customer(people, "Twice Ltd", email="twice@lead.test")
    lead = await qualified(people, "Twice")
    rs = await asyncio.gather(*(convert(people, lead) for _ in range(2)))
    assert [r.status_code for r in rs] == [200, 200], [r.text for r in rs]
    got = [r.json()["data"] for r in rs]
    assert got[0]["opportunity_id"] == got[1]["opportunity_id"] and got[0]["status"] == "CONVERTED"
    assert await count(db, Conversion, Conversion.lead_id == uuid.UUID(lead["id"])) == 1
    deals = await people.seller.data(f"/opportunities?filter=contact_id:{contact['id']}")
    assert len(deals) == 1
    deal = deals[0]
    # Contact found by its verified address, amount from the qualification, probability from the stage.
    assert (deal["account_id"], deal["amount"], deal["probability"], deal["status"]) == (contact["account_id"], "900", 60, "OPEN")
    actions = [e["action"] for e in await people.seller.data(f"/leads/{lead['id']}/history")]
    assert actions == ["convert", "qualify", "create"]


async def test_failed_conversion_leaves_nothing_behind(people, db):
    lead = await qualified(people, "No Contact")
    deals = await count(db, Opportunity)
    r = await convert(people, lead)
    assert r.status_code == 422 and code(r) == "CONTACT_REQUIRED"
    _, theirs = await customer(people, "Their Ltd", owner="Piseth Ros")
    r = await convert(people, lead, contact_id=theirs["id"])
    assert r.status_code == 422 and field(r) == ["contact_id"]
    account, mine = await customer(people, "Mine Ltd")
    other, _ = await customer(people, "Other Mine Ltd")
    assert field(await convert(people, lead, contact_id=mine["id"], account_id=other["id"])) == ["account_id"]
    assert field(await convert(people, lead, contact_id=mine["id"], stage_id=GONE)) == ["stage_id"]
    assert await count(db, Opportunity) == deals
    assert (await people.seller.data(f"/leads/{lead['id']}"))["status"] == "QUALIFIED"
    assert (await convert(people, lead, contact_id=mine["id"], account_id=account["id"])).status_code == 200


async def test_unverified_address_is_not_matched(people):
    account, _ = await customer(people, "Unproven Ltd")
    c = await people.steward.make("/contacts", account_id=account["id"], full_name="Unproven", preferred_language="en")
    await people.steward.make("/channels", contact_id=c["id"], medium="email", address="unproven@lead.test", verified=False)
    lead = await qualified(people, "Unproven")
    assert lead["matched_contact"] is None and code(await convert(people, lead)) == "CONTACT_REQUIRED"


async def test_ac_026_missing_need_blocks_qualification(people, db):
    lead = await new_lead(people, "Needless")
    r = await people.seller.post(f"/leads/{lead['id']}/qualify", {"row_version": lead["row_version"]})
    assert r.status_code == 422 and code(r) == "QUALIFICATION_INCOMPLETE" and field(r) == ["need"]
    assert (await people.seller.data(f"/leads/{lead['id']}"))["status"] == "NEW"
    await people.seller.make("/qualifications", lead_id=lead["id"], need="One course", budget="0", currency="KHR")
    done = await people.seller.make(f"/leads/{lead['id']}/qualify", 200, row_version=lead["row_version"])
    assert done["status"] == "QUALIFIED" and done["qualification"]["need"] == "One course"
    assert await count(db, Qualification, Qualification.lead_id == uuid.UUID(lead["id"])) == 1


async def test_every_missing_condition_is_listed(people):
    user, member = await new_member(people, "leaver@tonle.test")
    lead = await new_lead(people, "Unreachable", by=people.manager, owner_id=user["id"], channel_address="call back later")
    assert lead["reachable"] is False
    r = await people.admin.patch(f"/memberships/{member['id']}", {"active": False, "row_version": member["row_version"]})
    assert r.status_code == 200, r.text
    r = await people.manager.post(f"/leads/{lead['id']}/qualify", {"row_version": lead["row_version"]})
    assert field(r) == ["need", "channel_address", "owner_id"]


async def test_local_phone_needs_the_country(people):
    assert (await new_lead(people, "Phone A", channel_address="012 345 678"))["reachable"] is False
    lead = await new_lead(people, "Phone B", channel_address="012 345 678", country="KH")
    assert lead["reachable"] and lead["medium"] == "phone" and "345" not in lead["channel_address"]
    clear = await people.seller.make(f"/leads/{lead['id']}/reveal", 200)
    assert clear == {"address": "+85512345678", "original_input": "012 345 678"}
    assert (await people.seller_sr.post(f"/leads/{lead['id']}/reveal")).status_code == 404


@pytest.mark.parametrize("path,model,missing,body", [
    ("leads", Lead, "source_id", {"owner_id": GONE, "prospect_name": "x", "channel_address": "x@x.test", "score": 1}),  # AC-027
    ("sources", Source, "source_code", {"label": "x"}),  # AC-029
    ("routing-rules", RoutingRule, "source_id", {"branch_id": GONE, "priority": 1}),  # AC-031
    ("qualifications", Qualification, "lead_id", {"need": "x", "budget": 1, "currency": "USD"}),  # AC-033
])
async def test_ac_027_029_031_033_required_fields(people, db, path, model, missing, body):
    before = await count(db, model)
    r = await people.seller.post(f"/{path}", body)
    assert r.status_code == 422 and field(r) == [missing]
    r = await people.seller.post(f"/{path}", {**body, missing: "" if path == "sources" else GONE})
    assert r.status_code == 422 and missing in field(r)
    assert await count(db, model) == before


async def test_ac_028_source_survives_conversion(people):
    web = await pick(people, "sources", source_code="web")
    _, contact = await customer(people, "Webby Ltd")
    lead = await qualified(people, "Webby")
    deal_id = (await convert(people, lead, contact_id=contact["id"])).json()["data"]["opportunity_id"]
    after = await people.seller.data(f"/leads/{lead['id']}")
    assert after["source_id"] == web["id"] and (await people.seller.data(f"/opportunities/{deal_id}"))["source_label"] == web["label"]
    assert (await people.seller.data(f"/conversions?filter=lead_id:{lead['id']}"))[0]["source_label"] == web["label"]
    r = await people.seller.patch(f"/leads/{lead['id']}", {"source_id": GONE, "row_version": after["row_version"]})
    assert r.status_code == 422
    r = await people.seller.patch(f"/leads/{lead['id']}", {"score": 1, "row_version": after["row_version"]})
    assert r.status_code == 409 and code(r) == "INVALID_STATE"


async def test_ac_030_retired_source_takes_no_leads(people, db):
    src = await people.seller.make("/sources", source_code="radio", label="Radio")
    await new_lead(people, "On Air", source="radio")
    assert (await people.seller.patch(f"/sources/{src['id']}", {"active": False, "row_version": src["row_version"]})).status_code == 200
    r = await people.seller.post("/leads", {"source_id": src["id"], "owner_id": people.seller.user_id, "prospect_name": "Late", "channel_address": "l@l.test", "score": 1})
    assert r.status_code == 422 and code(r) == "INACTIVE_SOURCE"
    assert await count(db, Lead, Lead.source_id == uuid.UUID(src["id"])) == 1


async def test_ac_032_first_eligible_rule_wins(people):
    branches = {b["branch_code"]: b for b in await people.admin.data("/branches")}
    empty = await people.admin.make("/branches", branch_code="KEP", city="Kep")
    src = await people.manager.make("/sources", source_code="routed", label="Routed")
    for priority, branch in ((3, branches["PP"]), (2, branches["SR"]), (1, empty)):
        await people.manager.make("/routing-rules", source_id=src["id"], branch_id=branch["id"], priority=priority)
    r = await people.manager.post("/routing-rules", {"source_id": src["id"], "branch_id": empty["id"], "priority": 2})
    assert r.status_code == 409 and code(r) == "DUPLICATE_PRIORITY"
    chosen = await people.manager.data(f"/routing-rules/choose?source_id={src['id']}")
    assert chosen["priority"] == 2 and chosen["owner_name"] == "Piseth Ros"  # Kep has no seller, so its rule is not eligible
    lead = await new_lead(people, "Routed Lead", source="routed", by=people.manager, owner_id=chosen["owner_id"])
    assert lead["branch_id"] == branches["SR"]["id"] and lead["doc_no"].startswith("LEA-SR-")
    assert (await people.manager.get(f"/leads/{lead['id']}")).status_code == 404  # now in the other branch
    assert (await people.seller_sr.get(f"/leads/{lead['id']}")).status_code == 200
    rule = next(x for x in await people.manager.data(f"/routing-rules?filter=source_id:{src['id']}") if x["priority"] == 1)
    await new_member(people, "kep.seller@tonle.test", rbac.SELLER, "KEP")
    assert (await people.manager.data(f"/routing-rules/choose?source_id={src['id']}"))["id"] == rule["id"]


async def test_ac_034_negative_budget(people, db):
    lead = await new_lead(people, "Minus")
    before = await count(db, Qualification)
    r = await people.seller.post("/qualifications", {"lead_id": lead["id"], "need": "x", "budget": -1, "currency": "USD"})
    assert r.status_code == 422 and field(r) == ["budget"]
    assert await count(db, Qualification) == before


async def test_ac_035_out_of_scope_rows_are_404(people):
    _, contact = await customer(people, "Scoped Ltd")
    lead = await qualified(people, "Scoped")
    done = (await convert(people, lead, contact_id=contact["id"])).json()["data"]
    q = done["qualification"]["id"]
    for path in (f"/conversions/{done['conversion_id']}", f"/leads/{lead['id']}", f"/qualifications/{q}", f"/opportunities/{done['opportunity_id']}"):
        assert (await people.seller.get(path)).status_code == (await people.manager.get(path)).status_code == 200
        r = await people.seller_sr.get(path)
        assert r.status_code == 404 and r.json()["error"]["request_id"] and lead["id"] not in r.text and lead["doc_no"] not in r.text
    assert (await people.seller_sr.post(f"/leads/{lead['id']}/convert", {"row_version": 1, "stage_id": GONE, "close_date": CLOSE})).status_code == 404


async def test_ac_036_replays_return_one_id(people, db):
    _, contact = await customer(people, "Replay Ltd")
    lead = await qualified(people, "Replay")
    ids = {(await convert(people, lead, contact_id=contact["id"])).json()["data"]["conversion_id"] for _ in range(3)}
    assert len(ids) == 1 and await count(db, Conversion, Conversion.lead_id == uuid.UUID(lead["id"])) == 1


async def test_disqualify_only_from_new(people):
    lead = await new_lead(people, "Dead End")
    url = f"/leads/{lead['id']}/disqualify"
    assert (await people.seller.post(url, {"row_version": lead["row_version"], "reason": " "})).status_code == 422
    done = await people.seller.make(url, 200, row_version=lead["row_version"], reason="Spam")
    assert done["status"] == "DISQUALIFIED" and done["cancel_reason"] == "Spam"
    for action, body in (("qualify", {"need": "x"}), ("disqualify", {"reason": "x"}), ("convert", {"stage_id": GONE, "close_date": CLOSE})):
        r = await people.seller.post(f"/leads/{lead['id']}/{action}", {"row_version": done["row_version"], **body})
        assert r.status_code == 409 and code(r) == "INVALID_STATE"
    ready = await qualified(people, "Too Late")
    assert (await people.seller.post(f"/leads/{ready['id']}/disqualify", {"row_version": ready["row_version"], "reason": "x"})).status_code == 409


async def test_assignment_stays_in_scope(people):
    web = await pick(people, "sources", source_code="web")
    r = await people.seller.post("/leads", {"source_id": web["id"], "owner_id": people.seller_sr.user_id, "prospect_name": "x", "channel_address": "x@x.test", "score": 1})
    assert r.status_code == 422 and code(r) == "INELIGIBLE_OWNER"
    assert [o["id"] for o in await people.seller.data("/leads/owners")] == [people.seller.user_id]
    lead = await new_lead(people, "Handed Over")
    moved = await people.manager.patch(f"/leads/{lead['id']}", {"owner_id": people.seller_sr.user_id, "row_version": lead["row_version"]})
    assert moved.status_code == 200, moved.text
    assert (await people.seller.get(f"/leads/{lead['id']}")).status_code == 404
