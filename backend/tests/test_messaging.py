"""Email leaves through a real SMTP conversation with a small server on this computer."""
import asyncio
import smtplib
import socket
import ssl
import threading
from datetime import datetime, timedelta, timezone
from email import message_from_bytes, policy
from functools import partial

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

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


def _certificate(folder):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    day, now = timedelta(days=1), datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1).not_valid_before(now - day).not_valid_after(now + day)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False).sign(key, hashes.SHA256())
    )
    (folder / "cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (folder / "key.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return str(folder / "cert.pem"), str(folder / "key.pem")


@pytest.mark.parametrize("trusted", [False, True])
async def test_mail_server_with_an_unknown_certificate_gets_nothing(monkeypatch, tmp_path, trusted):
    cert, key = _certificate(tmp_path)
    heard: list[bytes] = []
    listener = socket.create_server(("127.0.0.1", 0))
    listener.settimeout(10)

    def serve():
        plain, _ = listener.accept()
        plain.sendall(b"220 test\r\n")
        plain.recv(1000)
        plain.sendall(b"250-test\r\n250 STARTTLS\r\n")
        plain.recv(1000)
        plain.sendall(b"220 go\r\n")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        try:
            with context.wrap_socket(plain, server_side=True) as safe:
                while line := safe.recv(1000):
                    heard.append(line)
                    safe.sendall(b"421 closing\r\n")
        except OSError:
            pass  # the client refused the certificate

    if trusted:
        monkeypatch.setattr(messaging.ssl, "create_default_context", partial(ssl.create_default_context, cafile=cert))
    for name, value in (("SMTP_HOST", "localhost"), ("SMTP_PORT", listener.getsockname()[1]), ("SMTP_FROM", "news@tonle.test"), ("SMTP_STARTTLS", True), ("SMTP_USER", "")):
        monkeypatch.setattr(get_settings(), name, value)
    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    with pytest.raises((messaging.Unavailable, smtplib.SMTPException)) as problem:
        await messaging.TRANSPORTS["smtp"](letter())
    thread.join(10)
    listener.close()
    assert bool(heard) is trusted
    assert trusted or "SSLCertVerificationError" in str(problem.value)
