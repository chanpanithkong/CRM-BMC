"""Signed exchange with outside systems (INT-01, INT-03, INT-05) and the customer's quote link (SEC-30)."""
import asyncio
import json
import time
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select, text, update

from app.core import ratelimit
from app.core.config import get_settings
from app.models.base import utc_now
from app.models.campaigns import Recipient
from app.models.governance import AuditEvent
from app.models.integration import OutboxEvent, Receipt
from app.models.platform import Notification
from app.models.quotes import Acceptance, QuoteLink
from app.models.sales import Lead
from app.services import connectors, outbox
from tests.conftest import API, code, count
from tests.sales import SIGNED, issued, new_deal, new_lead, pick, quote_act


class Server:
    """A receiving system on this computer that keeps each request and answers with `status`."""

    def __init__(self):
        self.seen, self.status = [], 200

    async def __aenter__(self):
        self.server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        self.url = f"http://127.0.0.1:{self.server.sockets[0].getsockname()[1]}/events"
        return self

    async def __aexit__(self, *_):
        self.server.close()

    async def _serve(self, reader, writer):
        head = (await reader.readuntil(b"\r\n\r\n")).decode()
        headers = {k.lower(): v for k, v in (x.split(": ", 1) for x in head.split("\r\n")[1:] if x)}
        self.seen.append((head.split("\r\n")[0], headers, await reader.readexactly(int(headers["content-length"]))))
        writer.write(f"HTTP/1.1 {self.status} X\r\nContent-Length: 0\r\nLocation: http://127.0.0.1:1/\r\nConnection: close\r\n\r\n".encode())
        await writer.drain()
        writer.close()


async def connect(people, purpose, **extra):
    row = await people.admin.make("/connectors", provider=f"Partner {uuid.uuid4().hex[:6]}", secret_ref="vault://x", purpose=purpose, **extra)
    made = await people.admin.make(f"/connectors/{row['id']}/new-secret", 200, row_version=row["row_version"])
    return made, made["signing_secret"]


async def call(http, row, secret, body, at=None, **headers):
    raw, stamp = json.dumps(body).encode(), str(int(at or time.time()))
    path = row["incoming_url"].split("/api/v1")[1]
    return await http.post(API + path, content=raw, headers={"X-CRM-Timestamp": stamp, "X-CRM-Signature": connectors.sign(secret, stamp, raw), **headers})


# ------------------------------------------------------------------ connectors
async def test_signing_secret_is_shown_once_and_stored_encrypted(people, db):
    row, secret = await connect(people, "BILLING", endpoint_url="https://billing.example.com/events")
    assert row["has_signing_secret"] and len(secret) >= 40
    for path in (f"/connectors/{row['id']}", "/connectors", f"/connectors/{row['id']}/history", "/audit-events?page_size=20"):
        assert secret not in (await people.admin.get(path)).text
    assert secret not in (await db.execute(text("SELECT signing_secret FROM connectors WHERE signing_secret IS NOT NULL"))).scalars().first()
    assert (await people.seller.post(f"/connectors/{row['id']}/new-secret", {"row_version": row["row_version"]})).status_code == 403
    cleared = await people.admin.patch(f"/connectors/{row['id']}", {"endpoint_url": None, "row_version": row["row_version"]})
    assert cleared.status_code == 200 and cleared.json()["data"]["endpoint_url"] is None


@pytest.mark.parametrize("url", ["http://billing.example.com", "ftp://x.example.com", "https://user:pw@x.example.com", "https://", "javascript:alert(1)"])
async def test_unsafe_addresses_are_refused(people, url):
    r = await people.admin.post("/connectors", {"provider": "Bad", "secret_ref": "v", "purpose": "BILLING", "endpoint_url": url})
    assert r.status_code == 422, url


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.1.9", "169.254.169.254", "::1", "::ffff:10.0.0.1", "fd00::1"])
async def test_a_public_name_cannot_lead_into_the_own_network(monkeypatch, ip):
    async def resolve(*_, **__):
        return [(0, 0, 0, "", (ip, 443))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
    with pytest.raises(outbox.DeliveryError, match="PRIVATE_ADDRESS"):
        await connectors.post_signed("https://billing.example.com/", "s", "k", {})


# ------------------------------------------------------------------ billing
async def test_int_03_won_deal_reaches_billing_once_and_is_confirmed(people, db, http):
    async with Server() as billing:
        row, secret = await connect(people, "BILLING", endpoint_url=billing.url)
        await db.execute(update(OutboxEvent).values(delivered_at=utc_now()), execution_options={"synchronize_session": False})
        await db.commit()
        deal = await new_deal(people, "Bill Me Ltd")
        q = await issued(people, deal)
        await quote_act(people.seller, q, "accept", **SIGNED)
        fresh = await people.seller.data(f"/opportunities/{deal['id']}")
        await people.seller.make(f"/opportunities/{deal['id']}/win", 200, row_version=fresh["row_version"])

        billing.status = 500
        assert await connectors.work(db) == (0, 1)
        event = next(e for e in await people.admin.data("/outbox?page_size=50") if e["connector_id"] == row["id"])
        assert (event["state"], event["last_error"], event["attempts"]) == ("PENDING", "HTTP_500", 1)
        billing.status = 302  # a redirect is no acknowledgement and is not followed
        await people.admin.make(f"/outbox/{event['id']}/retry", 200, row_version=event["row_version"])
        assert await connectors.work(db) == (0, 1)
        billing.status = 200
        event = await people.admin.data(f"/outbox/{event['id']}")
        await people.admin.make(f"/outbox/{event['id']}/retry", 200, row_version=event["row_version"])
        assert await connectors.work(db) == (1, 0) and await connectors.work(db) == (0, 0)

    line, headers, body = billing.seen[-1]
    assert line == "POST /events HTTP/1.1" and headers["idempotency-key"] == event["event_key"]
    assert headers["x-crm-signature"] == connectors.sign(secret, headers["x-crm-timestamp"], body)
    sent = json.loads(body)
    assert sent["customer_name"] == "Bill Me Ltd" and sent["event_id"] == f"deal.won:{deal['id']}"
    assert (sent["quote"]["number"], sent["quote"]["revision"], sent["quote"]["currency"], sent["quote"]["total"]) == (q["doc_no"], 1, "USD", q["total"])
    assert sent["quote"]["lines"][0]["quantity"] == 2 and "contact" not in body.decode().lower()

    report = {"event_id": "b-1", "type": "acknowledged", "reference": sent["event_id"]}
    assert (await call(http, row, secret, report)).json()["data"]["recorded"] is True
    assert (await call(http, row, secret, {**report, "event_id": "b-2"})).json()["data"]["recorded"] is False
    done = await people.admin.data(f"/outbox/{event['id']}")
    assert done["state"] == "CONFIRMED" and done["confirmed_at"]
    assert await count(db, Receipt, Receipt.connector_id == uuid.UUID(row["id"])) == 1
    assert code(await call(http, row, secret, {**report, "reference": "deal.won:none"})) == "INVALID_REFERENCE"


async def test_third_failure_alerts_the_administrators(people, db):
    row, _ = await connect(people, "BILLING", endpoint_url="http://127.0.0.1:1/")
    await db.execute(update(OutboxEvent).values(delivered_at=utc_now()), execution_options={"synchronize_session": False})
    await db.commit()
    deal = await new_deal(people, "Dead Line Ltd")
    q = await issued(people, deal)
    event = outbox.enqueue(db, uuid.UUID(row["id"]), f"deal.won:{deal['id']}", f"quotes/{q['id']}/revisions/1/USD")
    await db.commit()
    for n in (1, 2, 3):
        assert await count(db, Notification, Notification.topic == f"outbox:{event.id}") == 0
        event.next_attempt_at = utc_now()
        await db.commit()
        assert await connectors.work(db) == (0, 1), n
    assert await count(db, Notification, Notification.topic == f"outbox:{event.id}") >= 1


# ------------------------------------------------------------------ signatures (INT-05)
async def test_only_a_fresh_signature_of_this_connector_counts(people, http, db):
    row, secret = await connect(people, "BILLING")
    other, other_secret = await connect(people, "BILLING")
    body = {"event_id": "x", "type": "acknowledged", "reference": "y"}
    before = await count(db, Receipt)
    bad = [
        await call(http, row, "wrong", body), await call(http, row, other_secret, body), await call(http, row, secret, body, at=time.time() - 301),
        await call(http, row, secret, body, at=time.time() + 400), await call(http, row, secret, body, **{"X-CRM-Signature": ""}),
        await call(http, {"incoming_url": "/api/v1/callbacks/" + "0" * 64}, secret, body), await call(http, {"incoming_url": "/api/v1/callbacks/x"}, secret, body),
        await call(http, row, secret, body, **{"X-CRM-Timestamp": "soon"}),
    ]
    assert {(r.status_code, code(r)) for r in bad} == {(401, "INVALID_SIGNATURE")}
    tampered = await call(http, row, secret, body, **{"X-CRM-Signature": connectors.sign(secret, str(int(time.time())), b"{}")})
    assert tampered.status_code == 401 and await count(db, Receipt) == before
    assert code(await call(http, row, secret, {**body, "card_number": "4111"})) == "ERR_VALIDATION_FAILED"
    assert (await call(http, row, secret, {"event_id": "x" * 70_000})).status_code == 413
    # a connector nobody gave a secret to accepts nothing
    plain_row = await people.admin.make("/connectors", provider="No key", secret_ref="v", purpose="BILLING")
    assert (await call(http, plain_row, "", body)).status_code == 401


async def test_message_service_reports_count_once(people, http, db):
    row, secret = await connect(people, "MESSAGES")
    recipient = (await db.execute(select(Recipient).where(Recipient.delivery_state.in_(("SENT", "DELIVERED"))).limit(1))).scalar_one()
    recipient.provider_ref = f"ref-{uuid.uuid4().hex}"
    await db.commit()
    body = {"event_id": "m-1", "type": "bounced", "reference": recipient.provider_ref}
    assert (await call(http, row, secret, body)).json()["data"]["recorded"] is True
    assert (await call(http, row, secret, body)).json()["data"]["recorded"] is False
    await db.refresh(recipient)
    assert recipient.delivery_state == "BOUNCED"
    assert code(await call(http, row, secret, {**body, "reference": "nobody"})) == "INVALID_REFERENCE"
    assert code(await call(http, row, secret, {**body, "type": "acknowledged"})) == "WRONG_PURPOSE"


# ------------------------------------------------------------------ website enquiries (INT-01)
async def test_int_01_enquiry_becomes_one_assigned_lead(people, http, db):
    source = await pick(people, "sources", source_code="web")
    assert code(await people.admin.post("/connectors", {"provider": "Site", "secret_ref": "v", "purpose": "ENQUIRIES"})) == "ERR_VALIDATION_FAILED"
    row, secret = await connect(people, "ENQUIRIES", source_id=source["id"])
    body = {"external_key": "w-1", "name": "សុខ ដារ៉ា", "address": "web.visitor@lead.test", "message": "Two courses please"}
    first, again = await call(http, row, secret, body), await call(http, row, secret, body)
    assert first.status_code == again.status_code == 202
    assert (first.json()["data"]["repeated"], again.json()["data"]["repeated"]) == (False, True)
    lead = (await db.execute(select(Lead).where(Lead.prospect_name == "សុខ ដារ៉ា"))).scalar_one()
    assert (lead.status, lead.notes, lead.medium) == ("NEW", "Two courses please", "email") and lead.owner_id
    assert await count(db, Notification, Notification.href == f"/leads?open={lead.id}") == 1
    # the same person through a new form entry joins the open lead
    r = await call(http, row, secret, {**body, "external_key": "w-2", "address": "Web.Visitor@LEAD.test", "message": "Any news?"})
    assert r.json()["data"]["repeated"] is True
    await db.refresh(lead)
    assert lead.notes.startswith("Any news?") and "Two courses" in lead.notes
    assert await count(db, Lead, Lead.address_hash == lead.address_hash) == 1
    # two at the same moment still make one lead
    rs = await asyncio.gather(*(call(http, row, secret, {**body, "external_key": f"t-{n}", "address": "twin@lead.test"}) for n in range(4)))
    assert {x.status_code for x in rs} == {202}
    assert await count(db, Lead, Lead.prospect_name == "សុខ ដារ៉ា") == 2


async def test_enquiries_of_a_retired_source_are_refused_and_can_be_sent_again(people, http, db):
    source = await people.manager.make("/sources", source_code=f"s{uuid.uuid4().hex[:6]}", label="Old form")
    row, secret = await connect(people, "ENQUIRIES", source_id=source["id"])
    body = {"external_key": "r-1", "name": "Late", "address": "late@lead.test"}
    assert code(await call(http, row, secret, body)) == "NO_ROUTE"
    assert await count(db, Notification, Notification.topic == f"enquiries:{row['id']}") >= 1
    branch = next(b for b in await people.admin.data("/branches") if b["branch_code"] == "PP")
    await people.manager.make("/routing-rules", source_id=source["id"], branch_id=branch["id"], priority=1)
    assert (await call(http, row, secret, body)).json()["data"]["repeated"] is False
    await people.manager.patch(f"/sources/{source['id']}", {"active": False, "row_version": source["row_version"]})
    assert code(await call(http, row, secret, {**body, "external_key": "r-2"})) == "INACTIVE_SOURCE"
    assert await new_lead(people, "Unrelated")


# ------------------------------------------------------------------ the customer's quote link (SEC-30)
async def link_for(people, q):
    fresh = await people.seller.data(f"/quotes/{q['id']}")
    made = await people.seller.make(f"/quotes/{q['id']}/link", row_version=fresh["row_version"])
    return made["url"].split("#")[1], made


async def test_sec_30_customer_reads_and_accepts_online(people, http, db):
    q = await issued(people, await new_deal(people, "Online Ltd"))
    token, made = await link_for(people, q)
    assert timedelta(days=6, hours=23) < (await db.execute(select(QuoteLink.expires_at).where(QuoteLink.quote_id == uuid.UUID(q["id"])))).scalar_one() - utc_now() <= timedelta(days=7)
    raw = (await db.execute(text("SELECT token_hash FROM quote_links"))).scalars().all()
    assert token not in raw and "/quote-offer#" in made["url"]
    r = await http.post(f"{API}/quote-offers/view", json={"token": token})
    shown = r.json()["data"]
    assert r.headers["cache-control"] == "no-store" and shown["can_accept"] and shown["total"] == q["total"] and shown["account_name"] == "Online Ltd"
    assert not {"authors", "notes", "effective_discount_pct", "approvals", "owner_id"} & set(shown)
    assert (await http.post(f"{API}/quote-offers/accept", json={"token": token, "signer": "Sok Dara"})).status_code == 422
    body = {"token": token, "signer": "Sok Dara", "agreed": True}
    for _ in range(2):  # pressing twice changes nothing
        done = await http.post(f"{API}/quote-offers/accept", json=body)
        assert done.status_code == 200 and done.json()["data"]["accepted_by"] == "Sok Dara" and not done.json()["data"]["can_accept"]
    assert await count(db, Acceptance, Acceptance.quote_id == uuid.UUID(q["id"])) == 1
    event = (await db.execute(select(AuditEvent).where(AuditEvent.object_ref == f"quotes:{q['id']}", AuditEvent.action == "accept"))).scalar_one()
    assert event.role_code == "CUSTOMER" and event.ip_address and event.actor_id is None
    assert "Quote accepted online" in {n["title"] for n in (await people.seller.data("/notifications"))["items"]}
    assert (await people.seller.data(f"/quotes/{q['id']}"))["status"] == "ACCEPTED"


async def test_links_end_when_replaced_expired_or_forged(people, http, db):
    deal = await new_deal(people, "Links Ltd")
    q = await issued(people, deal)
    old, _ = await link_for(people, q)
    token, _ = await link_for(people, q)

    async def view(t):
        return await http.post(f"{API}/quote-offers/view", json={"token": t})

    assert code(await view(old)) == "INVALID_LINK" and (await view(token)).status_code == 200
    flipped = token[:30] + ("A" if token[30] != "A" else "B") + token[31:]
    for bad in (flipped, "", "x", "é", token[:-4]):
        assert code(await view(bad)) == "INVALID_LINK"
    newer = await issued(people, deal)
    assert (await view(token)).json()["data"]["can_accept"] is False
    r = await http.post(f"{API}/quote-offers/accept", json={"token": token, "signer": "A", "agreed": True})
    assert code(r) == "STALE_REVISION"
    token, _ = await link_for(people, newer)
    await db.execute(update(QuoteLink).where(QuoteLink.quote_id == uuid.UUID(newer["id"])).values(expires_at=utc_now()), execution_options={"synchronize_session": False})
    await db.commit()
    assert code(await view(token)) == "LINK_EXPIRED"
    fresh = await people.seller_sr.post(f"/quotes/{newer['id']}/link", {"row_version": 1})
    assert fresh.status_code == 404


async def test_quote_links_are_rate_limited(http):
    ratelimit.reset()
    limit = get_settings().AUTH_RATE_PER_MINUTE
    rs = [await http.post(f"{API}/quote-offers/view", json={"token": "x"}) for _ in range(limit + 1)]
    assert rs[-1].status_code == 429 and rs[0].status_code == 422
