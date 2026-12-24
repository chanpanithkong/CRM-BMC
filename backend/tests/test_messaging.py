"""Email leaves through a real SMTP conversation with a small server on this computer."""
import asyncio
from email import message_from_bytes, policy

import pytest

from app.core.config import get_settings
from app.services import messaging

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def mailbox(monkeypatch):
    """Accepts mail for anyone except gone@ (550, no such address) and busy@ (450, try again)."""
    received: list[bytes] = []

    async def serve(reader, writer):
        async def say(line):
            writer.write(line.encode() + b"\r\n")
            await writer.drain()

        await say("220 test")
        while line := await reader.readline():
            word = line.decode().upper()
            if word.startswith("RCPT"):
                await say("550 no such address" if "GONE@" in word else "450 try again" if "BUSY@" in word else "250 ok")
            elif word.startswith("DATA"):
                await say("354 go on")
                received.append(await reader.readuntil(b"\r\n.\r\n"))
                await say("250 ok")
            elif word.startswith("QUIT"):
                await say("221 bye")
                break
            else:
                await say("250 ok")
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    s = get_settings()
    for name, value in (("SMTP_HOST", "127.0.0.1"), ("SMTP_PORT", server.sockets[0].getsockname()[1]), ("SMTP_FROM", "Tonle <news@tonle.test>"), ("SMTP_STARTTLS", False), ("SMTP_USER", "")):
        monkeypatch.setattr(s, name, value)
    yield received
    server.close()


def letter(address="dara@example.test", medium="email"):
    return messaging.Message(medium=medium, address=address, subject="វគ្គសិក្សាថ្មី", body="សួស្តី Dara")


async def test_email_arrives_with_khmer_text(mailbox):
    sent = await messaging.TRANSPORTS["smtp"](letter())
    mail = message_from_bytes(mailbox[0], policy=policy.default)
    assert (mail["To"], mail["From"], mail["Subject"]) == ("dara@example.test", "Tonle <news@tonle.test>", "វគ្គសិក្សាថ្មី")
    assert "សួស្តី Dara" in mail.get_content()
    assert mail["Message-ID"].endswith("@tonle.test>") and sent


@pytest.mark.parametrize("address,error", [("gone@example.test", messaging.Bounced), ("busy@example.test", messaging.Unavailable)])
async def test_refused_addresses(mailbox, address, error):
    with pytest.raises(error):
        await messaging.TRANSPORTS["smtp"](letter(address))
    assert mailbox == []


async def test_no_server_means_wait_and_other_media_are_not_carried(mailbox, monkeypatch):
    with pytest.raises(messaging.Unsupported):
        await messaging.TRANSPORTS["smtp"](letter("+85512345678", "phone"))
    monkeypatch.setattr(get_settings(), "SMTP_PORT", 1)
    with pytest.raises(messaging.Unavailable):
        await messaging.TRANSPORTS["smtp"](letter())
