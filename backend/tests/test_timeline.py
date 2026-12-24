"""SRS 6.1: the account timeline."""
import uuid

from app.models.accounts import Contact
from tests.conftest import code
from tests.sales import at, new_deal, pick
from tests.test_accounts import merge, new_contact
from tests.test_support import queue


async def story(people, name):
    """A deal that moved and was lost, a call, a meeting and a resolved case, all for one account."""
    deal = await new_deal(people, name)
    contact = deal["contact_id"]
    await people.seller.make("/calls", contact_id=contact, duration_seconds=180, outcome="ANSWERED")
    await people.seller.make("/meetings", contact_id=contact, starts=at(hours=-30), ends=at(hours=-29))
    stage = await pick(people, "stages", label="Qualified") if any(s["label"] == "Qualified" for s in await people.seller.data("/stages")) else (await people.seller.data("/stages"))[0]
    r = await people.seller.patch(f"/opportunities/{deal['id']}", {"stage_id": stage["id"], "row_version": deal["row_version"]})
    assert r.status_code == 200, r.text
    lost = await people.seller.post(f"/opportunities/{deal['id']}/lose", {"row_version": r.json()["data"]["row_version"], "reason": "PRICE", "competitor": "None"})
    assert lost.status_code == 200, lost.text
    case = await people.agent.make("/cases", contact_id=contact, queue_id=(await queue(people))["id"], priority="HIGH", subject=f"{name} asks")
    return deal, case


async def read(who, account_id, **query):
    return await who.data(f"/accounts/{account_id}/timeline?" + "&".join(f"{k}={v}" for k, v in query.items()))


async def test_everything_in_one_list_newest_first(people):
    deal, case = await story(people, "Story House")
    items = (await read(people.manager, deal["account_id"]))["items"]
    assert {i["kind"] for i in items} == {"CALL", "MEETING", "DEAL_CREATED", "DEAL_STAGE", "DEAL_LOST", "CASE_OPENED"}
    assert [(i["at"], i["id"]) for i in items] == sorted(((i["at"], i["id"]) for i in items), reverse=True)
    assert items[-1]["kind"] == "MEETING"
    call = next(i for i in items if i["kind"] == "CALL")
    assert (call["seconds"], call["detail"], call["contact_name"], call["by_name"]) == (180, "ANSWERED", "Story House Contact", "Chan Sreyneang")
    lost = next(i for i in items if i["kind"] == "DEAL_LOST")
    assert (lost["ref"], lost["amount"], lost["currency"]) == (deal["doc_no"], "900", "USD")
    assert next(i for i in items if i["kind"] == "CASE_OPENED")["ref"] == case["doc_no"]


async def test_each_role_sees_its_own_parts(people):
    deal, _ = await story(people, "Parts House")
    seen = {}
    for who in ("seller", "agent", "steward"):
        seen[who] = {i["kind"] for i in (await read(getattr(people, who), deal["account_id"]))["items"]}
    assert seen["seller"] == {"CALL", "MEETING", "DEAL_CREATED", "DEAL_STAGE", "DEAL_LOST"}
    assert seen["agent"] == {"CASE_OPENED"}
    assert seen["steward"] == set()
    for who, status in (("seller_sr", 404), ("outsider", 403), ("auditor", 403)):
        r = await getattr(people, who).get(f"/accounts/{deal['account_id']}/timeline")
        assert r.status_code == status, (who, r.text)
    assert (await people.manager.get(f"/accounts/{uuid.uuid4()}/timeline")).status_code == 404


async def test_pages_never_repeat_or_skip(people):
    deal, _ = await story(people, "Paged House")
    whole = [(i["kind"], i["id"]) for i in (await read(people.manager, deal["account_id"]))["items"]]
    walked, cursor = [], None
    while True:
        page = await read(people.manager, deal["account_id"], limit=1, **({"cursor": cursor.replace("+", "%2B")} if cursor else {}))
        walked += [(i["kind"], i["id"]) for i in page["items"]]
        if not (cursor := page["next"]):
            break
    assert walked == whole
    r = await people.manager.get(f"/accounts/{deal['account_id']}/timeline?cursor=nonsense")
    assert r.status_code == 422, code(r)


async def test_a_merged_contact_keeps_its_history(people, db):
    deal, _ = await story(people, "Joined House")
    account = await people.steward.data(f"/accounts/{deal['account_id']}")
    keeper = await new_contact(people, account, "Kept Person")
    before = {(i["kind"], i["id"]) for i in (await read(people.manager, account["id"]))["items"]}
    r = await merge(people, account, keeper, {"id": deal["contact_id"]})
    assert r.status_code == 200, r.text
    assert (await db.get(Contact, uuid.UUID(deal["contact_id"]))).merged_into_id == uuid.UUID(keeper["id"])
    assert {(i["kind"], i["id"]) for i in (await read(people.manager, account["id"]))["items"]} == before
