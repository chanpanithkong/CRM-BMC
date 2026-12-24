import base64
import hashlib
import hmac
import secrets
import struct
import time
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Dict, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core.config import get_settings

# SEC-01: Argon2id, 64 MiB, 3 iterations, parallelism 1
_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1)
AUDIENCE = "crm-api"  # a token made for anything else is refused
_DUMMY_HASH = _ph.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(plain: str, password_hash: Optional[str]) -> bool:
    """Unknown accounts are checked against a dummy hash so response time does not reveal them."""
    try:
        ok = _ph.verify(password_hash or _DUMMY_HASH, plain)
    except (VerificationError, InvalidHashError):
        return False
    return ok and password_hash is not None


def _letters(text: str) -> str:
    return "".join(c for c in text.lower() if c.isalpha())


@lru_cache
def _common_passwords() -> frozenset[str]:
    from zxcvbn.frequency_lists import FREQUENCY_LISTS  # type: ignore[import-untyped, unused-ignore]  # 30,000 from known leaks

    return frozenset(FREQUENCY_LISTS["passwords"])


def validate_password_strength(password: str, *about: str) -> Optional[str]:
    """`about`: email, name or workspace of the person. Length and a list of known passwords, no rules on characters (OWASP ASVS 6.2)."""
    if len(password) < 10:
        return "Password must be at least 10 characters long."
    plain = password.lower()
    if plain in _common_passwords() or len(set(plain)) < 5:
        return "This password is too common. Choose another one."
    words = {"password", "customerrelationshipmanagement"} | {w for text in about for w in (_letters(text.split("@")[0]), *map(_letters, text.split()))}
    if _letters(plain) in words:
        return "Do not use your name, email or workspace as the password."
    return None


# --------------------------------------------------------------------------- access tokens (EdDSA)
@lru_cache
def _signing_key(secret: str) -> tuple[Ed25519PrivateKey, str]:
    key = Ed25519PrivateKey.from_private_bytes(hashlib.sha256(f"jwt:{secret}".encode()).digest())
    pub = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return key, hashlib.sha256(pub).hexdigest()[:16]


def create_token(kind: str, tenant_id: uuid.UUID, user_id: uuid.UUID, ttl: timedelta, **claims: str) -> str:
    key, kid = _signing_key(get_settings().JWT_SECRET_KEY)
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "tid": str(tenant_id), "type": kind, "jti": uuid.uuid4().hex, "aud": AUDIENCE, "iat": now, "exp": now + ttl, **claims}
    return jwt.encode(payload, key, algorithm="EdDSA", headers={"kid": kid})


def decode_token(token: str, kind: str) -> Dict[str, Any]:
    s = get_settings()
    kid = jwt.get_unverified_header(token).get("kid")
    for secret in filter(None, (s.JWT_SECRET_KEY, s.JWT_PREVIOUS_SECRET_KEY)):
        key, key_id = _signing_key(secret)
        if key_id == kid:
            payload = jwt.decode(token, key.public_key(), algorithms=["EdDSA"], audience=AUDIENCE, options={"require": ["exp", "sub", "tid", "aud"]})
            if payload.get("type") != kind:
                raise jwt.InvalidTokenError("Wrong token type")
            return payload
    raise jwt.InvalidTokenError("Unknown signing key")


# --------------------------------------------------------------------------- opaque refresh tokens
def new_refresh_token(tenant_id: uuid.UUID) -> str:
    """The tenant prefix is not secret; it lets the lookup run inside that tenant's RLS scope."""
    return f"{tenant_id.hex}.{secrets.token_urlsafe(32)}"


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


# --------------------------------------------------------------------------- TOTP (RFC 6238)
def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii")


def generate_totp_code(secret: str, for_time: Optional[int] = None, step: int = 30) -> str:
    counter = (for_time if for_time is not None else int(time.time())) // step
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    return f"{(struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def match_totp(secret: str, code: str, last_step: Optional[int] = None) -> Optional[int]:
    """Return the matching time step, or None. Steps up to `last_step` were already used (no replay)."""
    clean = code.replace(" ", "")
    now = int(time.time())
    for delta in (-1, 0, 1):
        step = now // 30 + delta
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(generate_totp_code(secret, step * 30), clean):
            return step
    return None


def build_totp_uri(account: str, secret: str, issuer: str = "CRM") -> str:
    label = urllib.parse.quote(f"{issuer}:{account}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={issuer}&digits=6&period=30"
