"""M02 acceptance: AC-013 to AC-024."""
import uuid

import pytest
from sqlalchemy import text

from app.core.crypto import blind_index
from app.models.accounts import Account, Call, Channel, Contact, Merge, Site
from app.services.contacts import promotable_channels
from tests.conftest import code, count

BAD = "00000000-0000-4000-8000-000000000000"


async def owner_id(people, name="Chan Sreyneang"):
    return next(o["id"] for o in await people.steward.data("/accounts/owners") if o["full_name"] == name)


async def new_account(people, name, owner="Chan Sreyneang"):
    return await people.steward.make("/accounts", legal_name=name, owner_id=await owner_id(people, owner), province="Phnom Penh")


async def new_contact(people, account, name, email=None, verified=True, lang="en"):
    c = await people.steward.make("/contacts", account_id=account["id"], full_name=name, preferred_language=lang)
    if email:
        await people.steward.make("/channels", contact_id=c["id"], medium="email", address=email, verified=verified)
    return c


async def merge(people, account, survivor, retired, by="steward"):
    row = await people.steward.data(f"/accounts/{account['id']}")
    body = {"survivor_id": survivor["id"], "retired_id": retired["id"], "reason": "Same person", "row_version": row["row_version"]}
    return await getattr(people, by).post(f"/accounts/{account['id']}/merge", body)


async def test_ac_013_merge_keeps_every_call(people, db):
    account = await new_account(people, "Merge House")
    a, b = await new_contact(people, account, "Kim Ly", "kim@merge.test"), await new_contact(people, account, "Kim Ly", "kim.ly@merge.test")
    for c in (a, b):
        db.add_all(Call(contact_id=uuid.UUID(c["id"]), duration_seconds=60, outcome="ANSWERED") for _ in range(3))
    await db.commit()
    r = await merge(people, account, a, b)
    assert r.status_code == 200, r.text
    active = await people.steward.data(f"/contacts?filter=account_id:{account['id']}")
    assert [c["id"] for c in active] == [a["id"]]
    detail = await people.steward.data(f"/contacts/{a['id']}")
    assert detail["activity_count"] == 6 and detail["merged_ids"] == [b["id"]]
    assert len(await people.steward.data(f"/channels?filter=contact_id:{a['id']}")) == 2


async def test_only_the_steward_merges(people):
    account = await new_account(people, "Not Yours")
    a, b = await new_contact(people, account, "A One"), await new_contact(people, account, "B Two")
    assert (await merge(people, account, a, b, by="manager")).status_code == 403
    assert (await merge(people, account, a, b, by="seller")).status_code == 403


async def test_ac_014_same_name_different_verified_channels_stay_apart(people):
    account = await new_account(people, "Two Daras")
    a = await new_contact(people, account, "Sok Dara", "dara.one@two.test")
    b = await new_contact(people, account, "Sok Dara", "dara.two@two.test")
    r = await people.steward.post(f"/accounts/{account['id']}/match", {})
    pair = next(c for c in r.json()["data"]["candidates"] if {c["contact_id"], c["candidate_id"]} == {a["id"], b["id"]})
    assert pair["basis"] == "SAME_NAME_ONLY" and pair["decision"] == "REVIEW"
    assert {c["id"] for c in await people.steward.data(f"/contacts?filter=account_id:{account['id']}")} == {a["id"], b["id"]}
    assert any("duplicate" in n["title"].lower() for n in (await people.steward.data("/notifications"))["items"])


@pytest.mark.parametrize("path,body,missing,model", [
    ("/accounts", {"owner_id": BAD, "province": "Kep"}, "legal_name", Account),
    ("/sites", {"street": "1", "city": "Kep"}, "account_id", Site),
    ("/contacts", {"full_name": "X", "preferred_language": "en"}, "account_id", Contact),
    ("/channels", {"medium": "email", "address": "x@x.test", "verified": False}, "contact_id", Channel),
], ids=["ac_015", "ac_017", "ac_019", "ac_021"])
async def test_missing_required_field_inserts_nothing(people, db, path, body, missing, model):
    before = await count(db, model)
    r = await people.steward.post(path, body)
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == missing
    assert await count(db, model) == before


async def test_ac_016_inactive_assignee_is_rejected(people):
    from tests.conftest import new_member
    user, _ = await new_member(people, "gone.seller@tonle.test")
    await people.admin.patch(f"/users/{user['id']}", {"active": False, "row_version": user["row_version"]})
    r = await people.steward.post("/accounts", {"legal_name": "No Owner", "owner_id": user["id"], "province": "Kep"})
    assert r.status_code == 422 and code(r) == "INELIGIBLE_OWNER"


async def test_ac_018_editing_one_site_leaves_the_other(people):
    account = await new_account(people, "Two Sites")
    a, b = [await people.steward.make("/sites", account_id=account["id"], street=s, city="Kep") for s in ("A Street", "B Street")]
    await people.steward.patch(f"/sites/{a['id']}", {"street": "Changed", "row_version": a["row_version"]})
    assert await people.steward.data(f"/sites/{b['id']}") == b


async def test_ac_020_khmer_name_round_trips(people):
    name = "សុខ ដារ៉ា"
    account = await new_account(people, "Khmer Names")
    c = await new_contact(people, account, name, lang="km")
    assert (await people.steward.data(f"/contacts/{c['id']}"))["full_name"] == name
    assert name in (await people.manager.get("/contacts/export")).content.decode("utf-8-sig")
    assert (await people.steward.get("/contacts/export")).status_code == 403  # no E flag


async def test_ac_022_unverified_mailbox_gets_no_promotion(people, db):
    account = await new_account(people, "Promo Test")
    await new_contact(people, account, "Pending Person", "pending@promo.test", verified=False)
    await new_contact(people, account, "Proven Person", "proven@promo.test", verified=True)
    found = {c.address for c in (await db.execute(promotable_channels())).scalars()}
    assert "proven@promo.test" in found and "pending@promo.test" not in found


async def test_changing_a_verified_address_makes_it_pending(people):
    account = await new_account(people, "Changed Address")
    c = await new_contact(people, account, "Mover", "old@move.test")
    ch = (await people.steward.data(f"/channels?filter=contact_id:{c['id']}"))[0]
    r = await people.steward.patch(f"/channels/{ch['id']}", {"address": "new@move.test", "row_version": ch["row_version"]})
    assert r.json()["data"]["state"] == "PENDING"


async def test_ac_024_either_id_opens_the_survivor(people):
    account = await new_account(people, "Redirects")
    a, b, c = [await new_contact(people, account, n) for n in ("First", "Second", "Third")]
    await merge(people, account, b, a)
    await merge(people, account, c, b)
    views = [await people.steward.data(f"/contacts/{x['id']}") for x in (a, b, c)]
    assert {v["id"] for v in views} == {c["id"]} and views[0]["redirected_from"] == a["id"]
    assert code(await merge(people, account, a, c)) == "INVALID_STATE"


async def test_channel_is_masked_encrypted_and_reveal_is_audited(people, db):
    account = await new_account(people, "Private Co")
    c = await new_contact(people, account, "Secretive", "secretive@private.test")
    r = await people.steward.get(f"/channels?filter=contact_id:{c['id']}")
    assert "secretive@" not in r.text
    ch = r.json()["data"][0]
    stored = (await db.execute(text("SELECT address, original_input FROM channels WHERE address_hash = :h"), {"h": blind_index("email:secretive@private.test")})).one()
    assert "secretive" not in " ".join(stored)
    assert (await people.marketer.post(f"/channels/{ch['id']}/reveal")).status_code == 403
    assert (await people.steward.post(f"/channels/{ch['id']}/reveal")).json()["data"]["address"] == "secretive@private.test"
    assert (await people.steward.data(f"/channels/{ch['id']}/history"))[0]["action"] == "reveal"
    found = await people.steward.data("/channels/find", params={"medium": "email", "address": "Secretive@PRIVATE.test"})
    assert [x["id"] for x in found] == [ch["id"]]


async def test_duplicate_channel_on_a_contact_is_refused(people):
    account = await new_account(people, "Doubles")
    c = await new_contact(people, account, "Twice", "twice@d.test")
    r = await people.steward.post("/channels", {"contact_id": c["id"], "medium": "email", "address": "TWICE@d.test", "verified": True})
    assert r.status_code == 409 and code(r) == "DUPLICATE_CHANNEL"


async def test_sellers_see_only_their_accounts_and_managers_their_branch(people):
    mine = {a["legal_name"] for a in await people.seller.data("/accounts?page_size=100")}
    assert "Angkor Learning" in mine and "Siem Reap Guides" not in mine
    assert [a["legal_name"] for a in await people.seller_sr.data("/accounts")] == ["Siem Reap Guides"]
    assert "Siem Reap Guides" not in {a["legal_name"] for a in await people.manager.data("/accounts?page_size=100")}
    hidden = (await people.seller_sr.data("/accounts"))[0]
    for path in (f"/accounts/{hidden['id']}", f"/accounts/{hidden['id']}/history"):
        assert (await people.seller.get(path)).status_code == 404
    contact = (await people.seller_sr.data("/contacts"))[0]
    assert (await people.seller.get(f"/contacts/{contact['id']}")).status_code == 404
    r = await people.seller.post("/sites", {"account_id": hidden["id"], "street": "x", "city": "x"})
    assert r.status_code == 422 and code(r) == "INVALID_REFERENCE"


async def test_seller_cannot_create_or_reassign_accounts(people):
    r = await people.seller.post("/accounts", {"legal_name": "Mine", "owner_id": people.seller.user_id, "province": "Kep"})
    assert r.status_code == 403
    a = next(x for x in await people.seller.data("/accounts") if x["legal_name"] == "Angkor Learning")
    r = await people.seller.patch(f"/accounts/{a['id']}", {"owner_id": people.seller_sr.user_id, "row_version": a["row_version"]})
    assert r.status_code == 403 and code(r) == "OWNER_CHANGE_DENIED"


async def test_merge_history_is_listed(people, db):
    rows = await people.steward.data("/merges")
    assert rows and rows[0]["survivor_name"] and rows[0]["actor_name"] == "Maly Chea"
    assert len(rows) == await count(db, Merge)
