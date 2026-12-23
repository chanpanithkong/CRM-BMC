"""M07 acceptance: AC-073 to AC-084."""
import asyncio
import uuid
from datetime import timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select, update

from app.models.accounts import Channel, Contact, Hold
from app.models.privacy import Preference, PrivacyRequest, Proof
from app.models.sales import Lead, Note
from app.services import consent, retention
from app.services.numbering import local_today
from tests.conftest import IS_POSTGRES, PASSWORDS, code, count, sign_in
from tests.sales import at, customer, new_deal, new_lead
from tests.test_accounts import merge, new_contact

GONE = str(uuid.uuid4())
SOON = (local_today() + timedelta(days=30)).isoformat()


@pytest_asyncio.fixture(scope="module")
async def reviewer(people):
    """The second data steward."""
    return await sign_in("reviewer@tonle.test", PASSWORDS["reviewer@tonle.test"])


async def reach(people, name, address=None, medium="email", contact=None):
    """A contact with one verified address."""
    contact = contact or (await customer(people, name))[1]
    address = address or f"{uuid.uuid4().hex[:10]}@pref.test"
    return contact, await people.steward.make("/channels", contact_id=contact["id"], medium=medium, address=address, verified=True, **({"country": "KH"} if medium == "phone" else {}))


async def grant(people, channel, purpose="MARKETING", days=-10, proof=True):
    p = await people.steward.make("/preferences", channel_id=channel["id"], purpose=purpose, decision="GRANTED", effective=at(days=days))
    if proof:
        await people.steward.make("/proofs", preference_id=p["id"], evidence_ref="form 1", captured=at(days=days))
    return await people.steward.data(f"/preferences/{p['id']}")


async def withdraw(people, p, **extra):
    v = (await people.steward.data(f"/preferences/{p['id']}"))["row_version"]
    return await people.steward.make(f"/preferences/{p['id']}/withdraw", 200, row_version=v, origin="email", **extra)


async def may(db, purpose, *channels):
    return len(await consent.allowed(db, purpose, [uuid.UUID(c["id"]) for c in channels]))


async def verified(people, contact, kind="ERASURE"):
    r = await people.steward.make("/privacy-requests", contact_id=contact["id"], request_type=kind, deadline=SOON)
    return await people.steward.make(f"/privacy-requests/{r['id']}/verify", 200, row_version=r["row_version"], identity_check="ID card shown")


async def test_ac_073_withdrawal_blocks_the_queue_but_not_the_reply(people, db):
    """The queue itself arrives with M08; this is the gate every sender must pass at dispatch."""
    _, ch = await reach(people, "Queue Ltd")
    p = await grant(people, ch)
    assert p["may_send"] and await may(db, "MARKETING", ch) == 1
    queued = [("MARKETING", ch), ("MARKETING", ch), ("SERVICE", ch)]
    out = await withdraw(people, p)
    assert out["decision"] == "WITHDRAWN" and not out["may_send"] and len(out["withdrawals"]) == 1
    assert [await may(db, purpose, c) for purpose, c in queued] == [0, 0, 1]
    assert code(await people.steward.post(f"/preferences/{p['id']}/withdraw", {"row_version": out["row_version"], "origin": "again"})) == "INVALID_STATE"


async def test_ac_074_two_redacted_one_deferred(people, db, reviewer):
    prefs = []
    for n in range(3):
        contact, ch = await reach(people, f"Redact {n} Ltd")
        prefs.append(await grant(people, ch))
        await verified(people, contact)
        if n == 1:
            await people.steward.make("/holds", contact_id=contact["id"], reason="Dispute", review_on=SOON)
    url = f"/preferences/{prefs[0]['id']}/redact"
    assert code(await people.steward.post(url, {"row_version": prefs[0]["row_version"], "reason": "x"})) == "SELF_APPROVAL"
    outs = [await reviewer.make(f"/preferences/{p['id']}/redact", 200, row_version=p["row_version"], reason="Erasure request") for p in prefs]
    assert [o["outcome"] for o in outs] == ["REDACTED", "DEFERRED", "REDACTED"]
    rows = {c.id: c for c in (await db.execute(select(Channel).where(Channel.id.in_([uuid.UUID(p["channel_id"]) for p in prefs])))).scalars()}
    got = [rows[uuid.UUID(p["channel_id"])] for p in prefs]
    assert [c.address == "Erased" for c in got] == [True, False, True]
    assert outs[0]["address"] is None and outs[0]["proofs"] and got[0].address_hash  # permitted evidence stays
    assert await people.steward.get("/notifications") and any("legal hold" in n["title"] for n in (await people.steward.data("/notifications"))["items"])


async def test_erasure_needs_a_verified_request(people, reviewer):
    contact, ch = await reach(people, "Bare Ltd")
    p = await grant(people, ch)
    body = {"row_version": p["row_version"], "reason": "x"}
    assert code(await reviewer.post(f"/preferences/{p['id']}/redact", body)) == "INVALID_STATE"
    await people.steward.make("/privacy-requests", contact_id=contact["id"], request_type="ERASURE", deadline=SOON)
    assert code(await reviewer.post(f"/preferences/{p['id']}/redact", body)) == "INVALID_STATE"
    assert (await people.seller.post(f"/preferences/{p['id']}/redact", body)).status_code == 403


@pytest.mark.parametrize("path,model,missing,body", [
    ("preferences", Preference, "channel_id", {"purpose": "MARKETING", "decision": "GRANTED", "effective": at()}),  # AC-075
    ("proofs", Proof, "preference_id", {"evidence_ref": "x", "captured": at(days=-1)}),  # AC-077
    ("holds", Hold, "contact_id", {"reason": "x", "review_on": SOON}),  # AC-081
    ("privacy-requests", PrivacyRequest, "contact_id", {"request_type": "ACCESS", "deadline": SOON}),  # AC-083
])
async def test_ac_075_077_081_083_required_fields(people, db, path, model, missing, body):
    before = await count(db, model)
    for extra in ({}, {missing: GONE}):
        r = await people.steward.post(f"/{path}", {**body, **extra})
        assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == missing
    assert (await people.seller.post(f"/{path}", {**body, missing: GONE})).status_code == 403
    assert await count(db, model) == before


async def test_ac_076_no_decision_means_no_promotion(people, db):
    contact, ch = await reach(people, "Silent Ltd")
    _, pending = await reach(people, "", contact=contact)
    await db.execute(update(Channel).where(Channel.id == uuid.UUID(pending["id"])).values(verified=False))
    await db.commit()
    assert [await may(db, p, ch, pending) for p in ("MARKETING", "SURVEY", "SERVICE")] == [0, 0, 1]
    later = await grant(people, ch, "SURVEY", days=2, proof=False)
    assert not later["may_send"]  # not in effect yet
    denied = await people.steward.make("/preferences", channel_id=ch["id"], purpose="MARKETING", decision="DENIED", effective=at(days=-1))
    assert not denied["may_send"]
    assert code(await people.steward.post("/preferences", {"channel_id": ch["id"], "purpose": "MARKETING", "decision": "GRANTED", "effective": at()})) == "DUPLICATE_PREFERENCE"


async def test_ac_078_email_proof_grants_no_sms(people, db):
    contact, email = await reach(people, "Proof Ltd")
    _, phone = await reach(people, "", "012 345 678", "phone", contact)
    await grant(people, email)
    sms = await grant(people, phone, proof=False)
    assert await may(db, "MARKETING", email, phone) == 1 and not sms["may_send"]
    for change in ({"purpose": "SURVEY"}, {"channel_id": phone["id"]}):  # evidence cannot be moved to another purpose
        assert (await people.steward.patch(f"/preferences/{sms['id']}", {**change, "row_version": sms["row_version"]})).status_code == 422


async def test_ac_079_scope(people):
    _, ch = await reach(people, "Hidden Ltd")
    out = await withdraw(people, await grant(people, ch))
    url = f"/withdrawals/{out['withdrawals'][0]['id']}"
    assert (await people.seller.get(url)).status_code == 200
    r = await people.seller_sr.get(url)
    assert r.status_code == 404 and r.json()["error"]["details"] is None


async def test_ac_080_the_latest_event_decides(people, db):
    _, ch = await reach(people, "Again Ltd")
    p = await withdraw(people, await grant(people, ch))
    url = f"/preferences/{p['id']}"
    early = await people.steward.patch(url, {"decision": "GRANTED", "effective": at(days=-5), "row_version": p["row_version"]})
    assert early.status_code == 422 and code(await people.steward.patch(url, {"effective": at(), "row_version": p["row_version"]})) == "INVALID_STATE"
    r = await people.steward.patch(url, {"decision": "GRANTED", "effective": at(), "row_version": p["row_version"]})
    assert r.status_code == 200 and not r.json()["data"]["may_send"]  # the old proof does not renew it
    await people.steward.make("/proofs", preference_id=p["id"], evidence_ref="form 2", captured=at())
    assert await may(db, "MARKETING", ch) == 1


async def test_a_refusal_follows_the_address(people, db):
    shared = f"{uuid.uuid4().hex[:8]}@family.test"
    _, a = await reach(people, "Twin A Ltd", shared)
    _, b = await reach(people, "Twin B Ltd", shared)
    pa, pb = await grant(people, a), await grant(people, b)
    assert await may(db, "MARKETING", a, b) == 2
    await withdraw(people, pa)
    assert await may(db, "MARKETING", a, b) == 0
    assert not (await people.steward.data(f"/preferences/{pb['id']}"))["may_send"]


async def test_consent_survives_a_merge(people, db):
    account, keep = await customer(people, "Merge Pref Ltd")
    gone = await new_contact(people, account, "Merge Pref B")
    _, ch = await reach(people, "", contact=gone)
    p = await withdraw(people, await grant(people, ch))
    await merge(people, account, keep, gone)
    assert (await people.steward.data(f"/preferences/{p['id']}"))["contact_id"] == keep["id"] and await may(db, "MARKETING", ch) == 0


async def test_ac_082_a_held_contact_survives_the_expiry_job(people, db):
    contacts = [(await customer(people, f"Dormant {n} Ltd", email=f"dormant{n}@old.test"))[1] for n in range(3)]
    busy = await new_deal(people, "Dormant deal Ltd")
    ids = [uuid.UUID(c["id"]) for c in contacts]
    old = {"updated_at": local_now() - timedelta(days=900)}
    await db.execute(update(Contact).where(Contact.id.in_([*ids, uuid.UUID(busy["contact_id"])])).values(**old))
    await db.commit()
    hold = await people.steward.make("/holds", contact_id=contacts[1]["id"], reason="Dispute", review_on=SOON)
    rule = await people.admin.make("/retention-rules", category="contacts", days=800)
    assert rule["preview"] == {"expired": 3, "eligible": 2, "held": 1}
    assert (await retention.apply(db))["contacts"] == 2
    await db.commit()

    async def names():
        rows = (await db.execute(select(Contact).where(Contact.id.in_(ids)).execution_options(populate_existing=True))).scalars()
        found = {c.id: c.full_name for c in rows}
        return [found[i] for i in ids]
    assert await names() == ["Erased", "Dormant 1 Ltd Contact", "Erased"]
    released = await people.steward.make(f"/holds/{hold['id']}/release", 200, row_version=hold["row_version"], reason="Settled")
    assert released["state"] == "RELEASED"
    assert (await retention.apply(db))["contacts"] == 1
    await db.commit()
    assert await names() == ["Erased"] * 3


def local_now():
    from app.models.base import utc_now
    return utc_now()


async def test_ac_084_no_file_before_identity_is_verified(people, db):
    contact, ch = await reach(people, "Access Ltd", "access@me.test")
    await people.seller.make("/notes", contact_id=contact["id"], body="Private remark", visibility="INTERNAL")
    r = await people.steward.make("/privacy-requests", contact_id=contact["id"], request_type="ACCESS", deadline=SOON)
    url = f"/privacy-requests/{r['id']}"
    assert not r["file_ready"] and (await people.steward.get(f"{url}/download")).status_code == 409
    assert code(await people.steward.post(f"{url}/complete", {"row_version": r["row_version"]})) == "INVALID_STATE"
    assert (await people.steward.post(f"{url}/verify", {"row_version": r["row_version"]})).status_code == 422
    v = await people.steward.make(f"{url}/verify", 200, row_version=r["row_version"], identity_check="Called back on the known number")
    f = await people.steward.get(f"{url}/download")
    assert f.status_code == 200 and "access@me.test" in f.text and "Private remark" not in f.text and "attachment" in f.headers["content-disposition"]
    assert (await people.seller.get(f"{url}/download")).status_code == 403
    done = await people.steward.make(f"{url}/complete", 200, row_version=v["row_version"])
    assert done["status"] == "COMPLETED" and code(await people.steward.post(f"{url}/complete", {"row_version": done["row_version"]})) == "INVALID_STATE"
    await db.execute(update(PrivacyRequest).where(PrivacyRequest.id == uuid.UUID(r["id"])).values(completed_at=local_now() - timedelta(days=8)))
    await db.commit()
    assert (await people.steward.get(f"{url}/download")).status_code == 409


async def test_erasure_covers_the_whole_person(people, db, reviewer):
    address = f"{uuid.uuid4().hex[:8]}@gone.test"
    contact, ch = await reach(people, "Forget Ltd", address)
    p = await withdraw(people, await grant(people, ch))
    note = await people.seller.make("/notes", contact_id=contact["id"], body="Likes tea", visibility="EXTERNAL")
    task = await people.seller.make("/tasks", owner_id=people.seller.user_id, contact_id=contact["id"], subject="Call them", due=at(days=1))
    lead = await new_lead(people, "Forget Person", channel_address=address)
    req = await verified(people, contact)
    url = f"/privacy-requests/{req['id']}/complete"
    assert code(await people.steward.post(url, {"row_version": req["row_version"]})) == "SELF_APPROVAL"
    hold = await people.steward.make("/holds", contact_id=contact["id"], reason="Court", review_on=SOON)
    wait = await reviewer.make(url, 200, row_version=req["row_version"])
    assert (wait["outcome"], wait["status"]) == ("DEFERRED", "VERIFIED") and wait["deferred_at"]
    assert (await people.steward.data(f"/contacts/{contact['id']}"))["full_name"] == "Forget Ltd Contact"
    await people.steward.make(f"/holds/{hold['id']}/release", 200, row_version=hold["row_version"], reason="Closed")
    done = await reviewer.make(url, 200, row_version=wait["row_version"])
    assert (done["outcome"], done["status"], done["contact_name"]) == ("REDACTED", "COMPLETED", "Erased")
    assert (await db.execute(select(Note.body).where(Note.id == uuid.UUID(note["id"])))).scalar_one() == "Erased"
    assert (await people.seller.data(f"/tasks/{task['id']}"))["subject"] == "Erased"
    row = (await db.execute(select(Lead).where(Lead.id == uuid.UUID(lead["id"])))).scalar_one()
    assert row.prospect_name == row.channel_address == row.original_input == "Erased"
    assert (await people.steward.data(f"/preferences/{p['id']}"))["erasure"] == "REDACTED"
    for path, body in (("/notes", {"contact_id": contact["id"], "body": "x", "visibility": "INTERNAL"}), ("/calls", {"contact_id": contact["id"], "duration_seconds": 1, "outcome": "ANSWERED"})):
        assert (await people.seller.post(path, body)).status_code == 409
    # The address comes back on someone else: the old withdrawal still counts.
    _, back = await reach(people, "Return Ltd", address)
    await people.steward.make("/preferences", channel_id=back["id"], purpose="MARKETING", decision="GRANTED", effective=at(days=-30))
    assert await may(db, "MARKETING", back) == 0


@pytest.mark.skipif(not IS_POSTGRES, reason="SQLite has no row locks")
async def test_a_hold_and_an_erasure_cannot_cross(people, db, reviewer):
    contact, _ = await reach(people, "Cross Ltd")
    req = await verified(people, contact)
    done, hold = await asyncio.gather(
        reviewer.post(f"/privacy-requests/{req['id']}/complete", {"row_version": req["row_version"]}),
        people.steward.post("/holds", {"contact_id": contact["id"], "reason": "x", "review_on": SOON}),
    )
    erased = done.status_code == 200 and done.json()["data"]["outcome"] == "REDACTED"
    assert erased != (hold.status_code == 201)
