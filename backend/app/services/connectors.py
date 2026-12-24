"""Signed exchange with outside systems (INT-01, INT-03, INT-05).

Both directions sign the same way: X-CRM-Signature is "v1=" plus the hex HMAC-SHA256, keyed with the
connector's signing secret, of "<X-CRM-Timestamp>.<request body>".
"""
import asyncio
import hashlib
import hmac
import ipaddress
import json
import secrets
import time
import uuid
from decimal import Decimal
from typing import Any, Optional
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.config import get_settings
from app.core.tenancy import set_tenant
from app.models.access import Tenant
from app.models.accounts import Account
from app.models.integration import Connector, OutboxEvent
from app.models.quotes import Acceptance, Product, Quote
from app.models.sales import Opportunity
from app.services import quotes as pricing
from app.services.crud import plain
from app.services.lookup import names
from app.services.notify import notify_role
from app.services.outbox import DeliveryError, dispatch

TOLERANCE = 300  # seconds a signed request stays valid
ALERT_AFTER = 3


def new_secret() -> str:
    return secrets.token_urlsafe(32)


def sign(secret: str, timestamp: str, body: bytes) -> str:
    return "v1=" + hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()


# ------------------------------------------------------------------ incoming
def key_of(connector: Connector) -> str:
    """Names the workspace and the connector. It is an address, not a secret: the signature is what counts."""
    return connector.tenant_id.hex + connector.id.hex


async def authenticate(db: AsyncSession, key: str, timestamp: str, signature: str, body: bytes) -> Optional[Connector]:
    """The connector that signed this request within the last minutes, or None for every kind of failure."""
    if len(key) != 64 or not timestamp.isdigit() or abs(time.time() - int(timestamp[:12])) > TOLERANCE:
        return None
    try:
        tenant_id, connector_id = uuid.UUID(key[:32]), uuid.UUID(key[32:])
    except ValueError:
        return None
    await set_tenant(db, tenant_id)
    stmt = select(Connector).join(Tenant, Tenant.id == Connector.tenant_id).where(Connector.id == connector_id, Tenant.active)
    row = (await db.execute(stmt)).scalar_one_or_none()
    expected = sign((row and row.signing_secret) or new_secret(), timestamp, body)
    return row if hmac.compare_digest(expected.encode(), signature.encode()) else None


# ------------------------------------------------------------------ outgoing
def private_host(host: str) -> bool:
    """Hosts the operator allowed inside the own network. Development may always use this computer."""
    s = get_settings()
    return host in s.CONNECTOR_PRIVATE_HOSTS or (not s.is_production and host in ("localhost", "127.0.0.1"))


def url_problem(url: str) -> Optional[str]:
    try:
        parts = urlsplit(url)
        host, _ = parts.hostname, parts.port
    except ValueError:
        return "Enter a complete web address"
    if parts.scheme not in ("http", "https") or not host or parts.username or parts.password or parts.fragment:
        return "Enter a complete web address, such as https://billing.example.com/events"
    if parts.scheme == "http" and not private_host(host):
        return "The address must start with https://"
    return None


async def _address(host: str, port: int) -> str:
    """Resolve once and connect to exactly that address, so a name cannot lead into the own network (SSRF)."""
    try:
        found = [info[4][0] for info in await asyncio.get_running_loop().getaddrinfo(host, port, type=1)]
    except OSError as exc:
        raise DeliveryError("HOST_NOT_FOUND") from exc
    if not private_host(host):
        for text in found:
            ip = ipaddress.ip_address(str(text).split("%")[0])
            if not (getattr(ip, "ipv4_mapped", None) or ip).is_global:
                raise DeliveryError("PRIVATE_ADDRESS")
    return str(found[0])


async def post_signed(url: str, secret: str, event_key: str, payload: dict[str, Any]) -> None:
    if url_problem(url):
        raise DeliveryError("INVALID_ADDRESS")
    target = httpx.URL(url)
    port = target.port or (443 if target.scheme == "https" else 80)
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    stamp = str(int(time.time()))
    headers = {
        "Host": target.netloc.decode(), "Content-Type": "application/json", "User-Agent": "CRM-Connector/1",
        "Idempotency-Key": event_key, "X-CRM-Timestamp": stamp, "X-CRM-Signature": sign(secret, stamp, body),
    }
    ip = await _address(target.host, port)
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client:
            resp = await client.post(target.copy_with(host=ip), content=body, headers=headers, extensions={"sni_hostname": target.host})
    except httpx.HTTPError as exc:
        raise DeliveryError(type(exc).__name__) from exc
    if not resp.is_success:
        raise DeliveryError(f"HTTP_{resp.status_code}")


async def won_deal(db: AsyncSession, event: OutboxEvent) -> dict[str, Any]:
    """INT-03. Each field is chosen: no card data (SEC-31), no contact person, no internal notes."""
    quote_id = uuid.UUID(event.payload_ref.split("/")[1])
    quote = (await db.execute(select(Quote).where(Quote.id == quote_id))).scalar_one()
    deal = (await db.execute(select(Opportunity).where(Opportunity.id == quote.opportunity_id))).scalar_one()
    tenant = (await db.execute(select(Tenant).where(Tenant.id == quote.tenant_id))).scalar_one()
    customer = (await db.execute(select(Account.legal_name).where(Account.id == quote.account_id))).scalar_one()
    accepted = (await db.execute(select(Acceptance.created_at).where(Acceptance.quote_id == quote.id))).scalar_one_or_none()
    lines = await pricing.lines_of(db, quote.id)
    skus = await names(db, Product.id, Product.sku, {x.product_id for x in lines})
    return {
        "event_id": event.event_key, "type": "deal.won", "workspace": tenant.slug, "deal_number": deal.doc_no, "customer_name": customer,
        "quote": {
            "number": quote.doc_no, "revision": quote.revision, "currency": quote.currency_code, "accepted_at": plain(accepted),
            "lines": [
                {"sku": skus.get(x.product_id), "label": x.label, "quantity": x.quantity, "unit_price": plain(x.unit_price), "amount": plain(x.quantity * Decimal(x.unit_price))}
                for x in lines
            ],
            **{k: plain(getattr(quote, k)) for k in ("subtotal", "discount_pct", "net", "tax_label", "tax_pct", "tax", "total", "exchange_rate")},
        },
    }


def connected() -> Any:
    return Connector.endpoint_url.is_not(None) & Connector.signing_secret.is_not(None)


async def work(db: AsyncSession) -> tuple[int, int]:
    """Send what is due to connectors that have an address. Everything else waits in the outbox."""
    async def transport(event: OutboxEvent) -> None:
        connector = (await db.execute(select(Connector).where(Connector.id == event.connector_id))).scalar_one()
        await post_signed(connector.endpoint_url or "", connector.signing_secret or "", event.event_key, await won_deal(db, event))
        return None

    async def failing(event: OutboxEvent) -> None:
        if event.attempts == ALERT_AFTER:
            await notify_role(db, rbac.ADMIN, "Delivery to a connector keeps failing", f"{event.event_key}: {event.last_error}", f"/outbox?open={event.id}", f"outbox:{event.id}", "WARNING")

    ready = select(Connector.id).where(connected(), Connector.purpose == "BILLING")
    return await dispatch(db, transport, limit=20, only=OutboxEvent.connector_id.in_(ready), on_failure=failing)
