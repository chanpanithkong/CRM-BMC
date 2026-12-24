"""Appendix L: contacts, then deals, then agreements and consent, from another system, with control totals."""
from datetime import timedelta

from sqlalchemy import func, select

from app.models.accounts import Channel, Contact
from app.models.integration import ImportedRecord, OutboxEvent
from app.models.privacy import Preference, Withdrawal
from app.models.renewals import Agreement
from app.models.sales import Loss, Opportunity
from app.services import consent
from app.services.numbering import local_today
from tests.conftest import code, count
from tests.test_integration import act, staged

CONTACTS = "source_key,account_name,full_name,preferred_language,email,province,owner_email"
DEALS = "source_key,contact_key,stage,amount,currency,close_date,status,closed_on,loss_reason"
AGREEMENTS = "source_key,deal_key,starts,ends,annual_amount,currency,status"
CONSENT = "source_key,contact_key,medium,address,purpose,decision,effective,evidence_ref"
TODAY = local_today()
PAST, SOON = (TODAY - timedelta(days=40)).isoformat(), (TODAY + timedelta(days=200)).isoformat()


async def load(people, source, kind, *lines, **extra):
    return await staged(people, "\n".join(lines) + "\n", source=source, kind=kind, **extra)


async def commit(people, source, kind, *lines, **extra):
    imp = await load(people, source, kind, *lines, **extra)
    checked = await act(people, imp, "validate")
    assert checked.status_code == 200, checked.text
    done = await act(people, imp, "commit")
    assert done.status_code == 200, done.text
    return checked.json()["data"], done.json()["data"]


def errors(data):
    return {e["row_no"]: e["error_code"] for e in data["errors"]}


async def contacts(people, source, n=3):
    await commit(people, source, "CONTACTS", CONTACTS, *(f"c{i},{source} Co,{source} Person {i},en,{source}{i}@mig.test,Kep,seller@tonle.test" for i in range(1, n + 1)))


async def test_deals_need_their_contacts_first(people):
    imp = await load(people, "order", "DEALS", DEALS, f"d1,c1,Proposal,10,USD,{SOON},,,")
    assert errors((await act(people, imp, "validate")).json()["data"]) == {1: "UNKNOWN_CONTACT"}


async def test_the_whole_past_of_a_customer_arrives(people, db):
    await contacts(people, "past")
    events = await count(db, OutboxEvent)
    seen, done = await commit(
        people, "past", "DEALS", DEALS,
        f"d1,c1,Proposal,1000.50,USD,{SOON},,,", f"d2,c2,Negotiation,400,USD,{PAST},WON,{PAST},", f"d3,c3,proposal,8000000,KHR,{PAST},LOST,{PAST},Price",
        f"d4,c1,Nowhere,1,USD,{SOON},,,", f"d5,c1,Proposal,-1,USD,{SOON},,,", f"d6,c1,Proposal,1,EUR,{SOON},,,", f"d1,c1,Proposal,1,USD,{SOON},,,",
        f"d7,c1,Proposal,1,USD,{PAST},WON,{SOON},", f"d8,c1,Proposal,1,USD,{PAST},LOST,{PAST},", "d9,c1,Proposal,1,USD,31/12/2026,,,",
        expected={"rows": 3, "USD": "1400.50", "KHR": 8000000},
    )
    assert errors(seen) == {4: "UNKNOWN_STAGE", 5: "INVALID_AMOUNT", 6: "INVALID_CURRENCY", 7: "DUPLICATE_IN_FILE", 8: "INVALID_CLOSED_ON", 9: "MISSING_LOSS_REASON", 10: "INVALID_CLOSE_DATE"}
    assert done["totals"] == done["expected"] == {"rows": "3", "USD": "1400.5", "KHR": "8000000"} and done["differences"] == {}
    keys = dict((await db.execute(select(ImportedRecord.source_key, ImportedRecord.record_id).where(ImportedRecord.source == "past", ImportedRecord.kind == "DEALS"))).all())
    won = (await db.execute(select(Opportunity).where(Opportunity.id == keys["d2"]))).scalar_one()
    assert won.status == "WON" and won.completed_at.date() <= TODAY - timedelta(days=39)
    assert await count(db, Loss, Loss.opportunity_id == keys["d3"], Loss.reason == "Price") == 1
    assert await count(db, OutboxEvent) == events  # an old sale is not sent to billing again
    assert {d["doc_no"] for d in await people.seller.data("/opportunities?page_size=100")} >= {won.doc_no}

    seen, _ = await commit(
        people, "past", "AGREEMENTS", AGREEMENTS, f"a1,d2,{PAST},{SOON},1200,USD,ACTIVE", f"a2,d2,{PAST},{SOON},1200,USD,ACTIVE", f"a3,d1,{PAST},{SOON},1,USD,ACTIVE",
        f"a4,d3,{PAST},{SOON},1,KHR,", f"a5,d1,{PAST},{SOON},1,KHR,", f"a6,d1,{SOON},{PAST},1,USD,", f"a7,none,{PAST},{SOON},1,USD,", f"a8,d1,{PAST},{SOON},5,USD,",
        expected={"rows": 2, "USD": 1205},
    )
    assert errors(seen) == {2: "DUPLICATE_AGREEMENT", 3: "DEAL_NOT_WON", 4: "DEAL_NOT_WON", 5: "CURRENCY_MISMATCH", 6: "INVALID_ENDS", 7: "UNKNOWN_DEAL"}
    rows = {a.status: a for a in (await db.execute(select(Agreement).where(Agreement.opportunity_id.in_(keys.values())))).scalars()}
    assert set(rows) == {"ACTIVE", "DRAFT"} and rows["ACTIVE"].opportunity_id == keys["d2"]
    assert (await people.seller.get(f"/agreements/{rows['ACTIVE'].id}")).json()["data"]["handoff"] is None


async def test_a_difference_in_the_totals_stops_the_whole_batch(people, db):
    await contacts(people, "sums")
    imp = await load(people, "sums", "DEALS", DEALS, f"d1,c1,Proposal,100,USD,{SOON},,,", f"d2,c1,Proposal,50,USD,{SOON},,,", expected={"rows": 2, "USD": 175})
    data = (await act(people, imp, "validate")).json()["data"]
    assert data["differences"] == {"USD": {"expected": "175", "found": "150"}}
    before = await count(db, Opportunity)
    r = await act(people, imp, "commit")
    assert code(r) == "CONTROL_TOTALS_DIFFER" and r.json()["error"]["details"] == [{"field": "USD", "message_en": "Expected 175, found 150"}]
    assert await count(db, Opportunity) == before and await count(db, ImportedRecord, ImportedRecord.source == "sums") == 0
    row = await people.admin.data(f"/imports/{imp['id']}")
    assert row["status"] == "VALIDATED"
    fixed = await people.admin.patch(f"/imports/{imp['id']}", {"row_version": row["row_version"], "expected": {"rows": 2, "USD": "150.00"}})
    assert fixed.status_code == 200 and fixed.json()["data"]["differences"] == {}
    assert code(await people.admin.patch(f"/imports/{imp['id']}", {"row_version": fixed.json()["data"]["row_version"], "source": "x"})) == "INVALID_STATE"
    assert (await act(people, imp, "commit")).json()["data"]["inserted_now"] == 2


async def test_records_that_do_not_land_undo_the_batch(people, db, monkeypatch):
    """The second count reads the tables, so a fault while saving is noticed too."""
    from app.services import migration
    await contacts(people, "lost")
    imp = await load(people, "lost", "DEALS", DEALS, f"d1,c1,Proposal,100,USD,{SOON},,,")
    await act(people, imp, "validate")
    whole = migration._write_deal

    async def short(db_, imp_, branch, c, user_id):
        c.found["amount"] -= 1
        return await whole(db_, imp_, branch, c, user_id)

    monkeypatch.setitem(migration._WRITERS, "DEALS", short)
    before = await count(db, Opportunity)
    assert code(await act(people, imp, "commit")) == "CONTROL_TOTALS_DIFFER"
    assert await count(db, Opportunity) == before


async def test_missing_consent_stays_unknown(people, db):
    await contacts(people, "say", 5)
    seen, done = await commit(
        people, "say", "CONSENT", CONSENT,
        f"p1,c1,email,say1@mig.test,MARKETING,GRANTED,{PAST},form 12", "p2,c2,email,say2@mig.test,MARKETING,,,", f"p3,c3,email,say3@mig.test,MARKETING,WITHDRAWN,{PAST},",
        f"p4,c4,email,say4@mig.test,MARKETING,GRANTED,{PAST},", f"p5,c4,email,other@mig.test,MARKETING,DENIED,{PAST},", f"p6,c1,email,say1@mig.test,MARKETING,DENIED,{PAST},",
        f"p7,c5,email,say5@mig.test,MARKETING,GRANTED,{SOON},x", f"p8,c5,email,say5@mig.test,GOSSIP,GRANTED,{PAST},x",
    )
    assert errors(seen) == {4: "MISSING_EVIDENCE_REF", 5: "UNKNOWN_ADDRESS", 6: "DUPLICATE_PREFERENCE", 7: "INVALID_EFFECTIVE", 8: "INVALID_PURPOSE"}
    assert done["inserted_now"] == 3
    ids = dict((await db.execute(select(Contact.external_key, Channel.id).join(Channel, Channel.contact_id == Contact.id).where(Contact.external_source == "say"))).all())
    decisions = dict((await db.execute(select(Preference.channel_id, Preference.decision).where(Preference.channel_id.in_(ids.values())))).all())
    assert decisions == {ids["c1"]: "GRANTED", ids["c3"]: "WITHDRAWN"}
    assert await count(db, Withdrawal, Withdrawal.origin == f"Import {done['doc_no']}") == 1
    # An imported address is not proven yet, so permission alone sends nothing.
    assert await consent.allowed(db, "MARKETING", ids.values()) == set()
    for channel in (await db.execute(select(Channel).where(Channel.id.in_(ids.values())))).scalars():
        channel.verified = True
    await db.commit()
    assert await consent.allowed(db, "MARKETING", ids.values()) == {ids["c1"]}


async def test_the_same_file_again_adds_nothing(people, db):
    await contacts(people, "twice")
    line = f"d1,c1,Proposal,100,USD,{SOON},,,"
    await commit(people, "twice", "DEALS", DEALS, line)
    again = await load(people, "twice", "DEALS", DEALS, line)
    assert errors((await act(people, again, "validate")).json()["data"]) == {1: "DUPLICATE_SOURCE_KEY"}
    assert (await db.execute(select(func.count(ImportedRecord.id)).where(ImportedRecord.source == "twice"))).scalar_one() == 1


async def test_a_file_is_checked_against_its_own_kind(people):
    f = await load(people, "kinds", "DEALS", CONTACTS, "1,2,3,4,5,6,7")
    assert code(await act(people, f, "validate")) == "INVALID_FILE"
    base = {"file_key": f["file_key"], "digest": f["digest"], "source": "k"}
    for extra, name in (({"kind": "DEALS", "mapping": {"full_name": "x"}}, "mapping"), ({"kind": "CONSENT", "expected": {"USD": 1}}, "expected"), ({"kind": "OTHER"}, "kind")):
        r = await people.admin.post("/imports", {**base, **extra})
        assert r.status_code == 422 and r.json()["error"]["details"][0]["field"].startswith(name), r.text
