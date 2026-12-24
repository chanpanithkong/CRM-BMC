"""Outgoing messages: claim, check, send once. Which service carries them is configuration (INT-02, OD-06)."""
import asyncio
import re
import secrets
import smtplib
import ssl
from dataclasses import dataclass
from datetime import timedelta
from email.message import EmailMessage
from typing import Any, Awaitable, Callable, Optional, Union

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.core.config import get_settings
from app.models.base import utc_now

BULK = {"synchronize_session": False}
UNCERTAIN_AFTER = timedelta(minutes=15)


@dataclass(frozen=True)
class Message:
    medium: str
    address: str
    subject: str
    body: str


@dataclass(frozen=True)
class Sent:
    ref: str
    delivered: bool = False  # the service already knows it arrived


class Unavailable(Exception):
    """The service could not be reached and nothing was sent: safe to try again later."""


class Bounced(Exception):
    """The service refused this address for good."""


class Unsupported(Exception):
    """This service does not carry this kind of address."""


Transport = Callable[[Message], Awaitable[Sent]]


async def _simulate(message: Message) -> Sent:
    """Development: nothing leaves the computer."""
    return Sent(f"SIMULATED-{secrets.token_hex(8)}", delivered=True)


def _smtp_send(message: Message) -> str:
    s = get_settings()
    mail = EmailMessage()
    ref = f"<{secrets.token_hex(16)}@{s.SMTP_FROM.rpartition('@')[2].rstrip('>')}>"
    mail["From"], mail["To"], mail["Subject"], mail["Message-ID"] = s.SMTP_FROM, message.address, message.subject, ref
    mail.set_content(message.body)
    try:
        server = smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=20)
    except OSError as exc:
        raise Unavailable(type(exc).__name__) from exc
    with server:
        try:
            if s.SMTP_STARTTLS:
                server.starttls(context=ssl.create_default_context())  # without a context Python does not check the certificate
            if s.SMTP_USER:
                server.login(s.SMTP_USER, s.SMTP_PASSWORD)
        except (smtplib.SMTPException, OSError) as exc:
            raise Unavailable(type(exc).__name__) from exc
        try:
            server.send_message(mail)
        except smtplib.SMTPRecipientsRefused as exc:
            code = next(iter(exc.recipients.values()))[0]
            raise (Bounced if code >= 500 else Unavailable)(str(code)) from exc
    return ref


async def _smtp(message: Message) -> Sent:
    if message.medium != "email":
        raise Unsupported(message.medium)
    return Sent(await asyncio.to_thread(_smtp_send, message))


TRANSPORTS: dict[str, Transport] = {"simulate": _simulate, "smtp": _smtp}


def mode() -> str:
    s = get_settings()
    return s.MESSAGE_TRANSPORT or ("simulate" if s.ENVIRONMENT == "development" else "off")


def transport() -> Optional[Transport]:
    """None while no message service is connected."""
    return TRANSPORTS.get(mode())


def one_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


async def deliver(db: AsyncSession, model: Any, row_id: Any, prepare: Callable[[Any], Awaitable[Union[Message, str]]]) -> Optional[Sent]:
    """Send one pending row at most once. `prepare` runs at the last moment and returns the message, or why it must not go.

    The claim is saved before the message leaves: a crash in between leaves the row uncertain, and it is never sent again.
    """
    send = transport()
    if send is None:
        return None
    stmt = select(model).where(model.id == row_id, model.delivery_state == "PENDING").with_for_update(skip_locked=True).execution_options(populate_existing=True)
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        await db.rollback()
        return None
    message = await prepare(row)
    if isinstance(message, str):
        row.delivery_state, row.last_error = "SUPPRESSED", message
    else:
        row.delivery_state, row.claimed_at = "SENDING", utc_now()
    try:
        await db.commit()
    except StaleDataError:  # another worker was faster (SQLite has no row locks)
        await db.rollback()
        return None
    if isinstance(message, str):
        return None
    try:
        sent = await send(message)
    except Unavailable:
        row.delivery_state, row.claimed_at = "PENDING", None
        await db.commit()
        raise
    except Unsupported:
        row.delivery_state, row.last_error = "SUPPRESSED", "UNSUPPORTED_MEDIUM"
        await db.commit()
        return None
    except Exception as exc:  # noqa: BLE001  it may or may not have arrived: record the attempt, do not repeat it
        row.delivery_state = "BOUNCED" if isinstance(exc, Bounced) else "FAILED"
        row.sent_at, row.last_error = utc_now(), type(exc).__name__
        await db.commit()
        return None
    row.delivery_state, row.sent_at, row.provider_ref = "SENT", utc_now(), sent.ref
    await db.commit()
    return sent


async def give_up_uncertain(db: AsyncSession, model: Any) -> None:
    """Rows claimed by a worker that stopped mid-send. They may have arrived, so they are not repeated."""
    old = utc_now() - UNCERTAIN_AFTER
    stmt = update(model).where(model.delivery_state == "SENDING", model.claimed_at < old).values(
        delivery_state="FAILED", sent_at=model.claimed_at, last_error="UNCERTAIN", updated_at=utc_now(), row_version=model.row_version + 1)
    await db.execute(stmt, execution_options=BULK)
    await db.commit()
