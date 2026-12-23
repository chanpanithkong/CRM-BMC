"""Builders shared by the M03 to M07 tests."""
import uuid
from datetime import timedelta

from app.models.base import utc_now
from app.services.numbering import local_today
from tests.conftest import code
from tests.test_accounts import new_account, new_contact

CLOSE = (local_today() + timedelta(days=30)).isoformat()


def at(**delta) -> str:
    return (utc_now() + timedelta(**delta)).isoformat()


async def customer(people, name, owner="Chan Sreyneang", email=None):
    account = await new_account(people, name, owner)
    return account, await new_contact(people, account, f"{name} Contact", email)


async def pick(people, path, **match):
    rows = await people.seller.data(f"/{path}?page_size=100")
    return next(r for r in rows if all(r[k] == v for k, v in match.items()))


async def new_lead(people, name, source="web", by=None, **extra):
    by = by or people.seller
    src = await pick(people, "sources", source_code=source)
    body = {"source_id": src["id"], "owner_id": by.user_id, "prospect_name": name, "channel_address": f"{name.replace(' ', '.').lower()}@lead.test", "score": 50}
    return await by.make("/leads", **{**body, **extra})


async def qualified(people, name, **extra):
    lead = await new_lead(people, name, **extra)
    return await people.seller.make(f"/leads/{lead['id']}/qualify", 200, row_version=lead["row_version"], need="Two courses", budget="900", currency="USD")


async def new_deal(people, name, amount="900", probability=60, stage="Proposal", **extra):
    account, contact = await customer(people, name)
    st = await pick(people, "stages", label=stage)
    body = {"account_id": account["id"], "contact_id": contact["id"], "owner_id": people.seller.user_id, "stage_id": st["id"], "amount": amount, "probability": probability, "close_date": CLOSE}
    return await people.seller.make("/opportunities", **{**body, **extra})


# ------------------------------------------------------------------ quotations
EXPIRES = (local_today() + timedelta(days=30)).isoformat()


async def product(people, price="500", currency="USD"):
    return await people.manager.make("/products", sku=f"S-{uuid.uuid4().hex[:8]}", label="Course", unit_price=price, currency=currency)


async def new_quote(people, deal, discount="0", by=None, lines=(("500", 2),), tax="VAT", currency="USD"):
    by = by or people.seller
    q = await by.make("/quotes", opportunity_id=deal["id"], expires=EXPIRES, discount_pct=discount, tax_label=tax)
    for price, quantity in lines:
        p = await product(people, price, currency)
        await by.make("/quote-lines", parent_id=q["id"], product_id=p["id"], quantity=quantity, unit_price=price)
    return await by.data(f"/quotes/{q['id']}")


async def quote_act(caller, q, name, status=200, **body):
    fresh = await caller.data(f"/quotes/{q['id']}")
    return await caller.make(f"/quotes/{q['id']}/{name}", status, row_version=fresh["row_version"], **body)


async def refuse(caller, q, name, **body):
    fresh = await caller.data(f"/quotes/{q['id']}")
    r = await caller.post(f"/quotes/{q['id']}/{name}", {"row_version": fresh["row_version"], **body})
    assert r.status_code in (403, 409), r.text
    return code(r)


async def issued(people, deal, **kw):
    return await quote_act(people.seller, await new_quote(people, deal, **kw), "issue")
SIGNED = {"signer": "Sok Dara", "evidence_ref": "PO-77"}
