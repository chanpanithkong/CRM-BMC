"""Builders shared by the M03 to M05 tests."""
from datetime import timedelta

from app.models.base import utc_now
from app.services.numbering import local_today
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
