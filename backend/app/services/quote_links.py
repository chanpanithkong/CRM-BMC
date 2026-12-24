"""Links that let a customer read and accept one issued quote without an account (SEC-30)."""
import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import signature
from app.core.exceptions import conflict, field_error
from app.core.tenancy import current_tenant, set_tenant
from app.models.access import Tenant
from app.models.base import utc_now
from app.models.quotes import Quote, QuoteLink


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def create(db: AsyncSession, quote: Quote) -> tuple[str, QuoteLink]:
    """256 random bits, signed. The link ends with the quote's last day if that comes first. Caller commits."""
    now = utc_now()
    for old in (await db.execute(select(QuoteLink).where(QuoteLink.quote_id == quote.id, QuoteLink.revoked_at.is_(None)))).scalars():
        old.revoked_at = now
    raw = current_tenant(db).bytes + secrets.token_bytes(32)
    token = base64.urlsafe_b64encode(raw + signature("quote-link", raw)).decode()
    last = datetime.combine(quote.expires + timedelta(days=1), time.min, ZoneInfo(get_settings().TZ))
    link = QuoteLink(quote_id=quote.id, token_hash=_hash(token), expires_at=min(now + timedelta(days=get_settings().QUOTE_LINK_DAYS), last))
    db.add(link)
    await db.flush()
    return token, link


async def find(db: AsyncSession, token: str) -> QuoteLink:
    invalid = field_error("token", "This link is not valid", "INVALID_LINK")
    try:
        raw = base64.b64decode(token, altchars=b"-_", validate=True)
    except ValueError:
        raise invalid
    if len(raw) != 64 or not hmac.compare_digest(signature("quote-link", raw[:48]), raw[48:]):
        raise invalid
    await set_tenant(db, uuid.UUID(bytes=raw[:16]))
    stmt = select(QuoteLink).join(Tenant, Tenant.id == QuoteLink.tenant_id).where(QuoteLink.token_hash == _hash(token), QuoteLink.revoked_at.is_(None), Tenant.active)
    link = (await db.execute(stmt)).scalar_one_or_none()
    if link is None:
        raise invalid
    if link.expires_at <= utc_now():
        raise conflict("LINK_EXPIRED", "This link has expired. Ask your contact for a new one.", "តំណនេះផុតកំណត់ហើយ។ សូមស្នើសុំតំណថ្មីពីអ្នកទំនាក់ទំនងរបស់អ្នក។")
    return link
