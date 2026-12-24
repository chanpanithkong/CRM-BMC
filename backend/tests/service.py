"""Builders shared by the M08 to M13 tests."""
import uuid
from datetime import timedelta

import pytest

from app.core.crypto import blind_index
from app.models.accounts import Account, Channel, Contact
from app.models.base import utc_now
from app.models.privacy import Preference, Proof
from app.services import messaging


class Post:
    """A message service that keeps what it was given."""

    def __init__(self):
        self.sent, self.fail = [], {}

    async def __call__(self, message):
        error = self.fail.get(message.address)
        if error:
            raise error
        self.sent.append(message)
        return messaging.Sent(uuid.uuid4().hex)

    def to(self, address):
        return [m for m in self.sent if m.address == address]


@pytest.fixture
def post(monkeypatch):
    service = Post()
    monkeypatch.setitem(messaging.TRANSPORTS, "test", service)
    monkeypatch.setattr(messaging, "mode", lambda: "test")
    return service


async def audience(db, people, name, size, agreed=True, address=None):
    """An account whose contacts agreed to promotions, written directly because there may be a hundred of them."""
    account = Account(legal_name=name, owner_id=uuid.UUID(people.seller.user_id), province=name)
    db.add(account)
    await db.flush()
    long_ago, out = utc_now() - timedelta(days=9), []
    for n in range(size):
        contact = Contact(account_id=account.id, full_name=f"{name} {n}", preferred_language="en")
        db.add(contact)
        await db.flush()
        mail = address or f"{uuid.uuid4().hex[:12]}@reach.test"
        channel = Channel(contact_id=contact.id, medium="email", address=mail, original_input=mail, address_hash=blind_index(mail), verified=True, updated_at=long_ago, created_at=long_ago)
        db.add(channel)
        await db.flush()
        if agreed:
            p = Preference(channel_id=channel.id, purpose="MARKETING", decision="GRANTED", effective=long_ago)
            db.add(p)
            await db.flush()
            db.add(Proof(preference_id=p.id, evidence_ref="form", captured=long_ago))
        out.append(channel)
    await db.commit()
    return account, out


async def act(caller, path, row, name, status=200, **body):
    fresh = await caller.data(f"/{path}/{row['id']}")
    return await caller.make(f"/{path}/{row['id']}/{name}", status, row_version=fresh["row_version"], **body)


async def refused(caller, path, row, name, **body):
    fresh = await caller.data(f"/{path}/{row['id']}")
    r = await caller.post(f"/{path}/{row['id']}/{name}", {"row_version": fresh["row_version"], **body})
    assert r.status_code in (403, 409, 422), r.text
    return r.json()["error"]["code"]
