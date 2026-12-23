"""Field encryption (AES-256-GCM), blind indexes for exact lookups, and masking (SEC-16, NFR-35)."""
import base64
import hashlib
import hmac
import re
import secrets
from typing import Any, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings


def _key(purpose: str) -> bytes:
    return hashlib.sha256(f"{purpose}:{get_settings().DATA_ENCRYPTION_KEY}".encode()).digest()


def encrypt(value: str) -> str:
    nonce = secrets.token_bytes(12)
    return "v1:" + base64.b64encode(nonce + AESGCM(_key("field")).encrypt(nonce, value.encode(), None)).decode()


def decrypt(value: str) -> str:
    raw = base64.b64decode(value.removeprefix("v1:"))
    return AESGCM(_key("field")).decrypt(raw[:12], raw[12:], None).decode()


def blind_index(value: str) -> str:
    """Keyed hash: supports equality search on encrypted data without revealing it."""
    return hmac.new(_key("index"), value.encode(), hashlib.sha256).hexdigest()


class EncryptedString(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Optional[str], dialect: Any) -> Optional[str]:
        return None if value is None else encrypt(value)

    def process_result_value(self, value: Optional[str], dialect: Any) -> Optional[str]:
        return None if value is None else decrypt(value)


MASK = "••••••"
_SECRET_KEYS = re.compile(r"password|secret|token|totp|mfa_code", re.I)
_CONTACT_KEYS = re.compile(r"address|email|phone|original_input", re.I)


def mask_address(value: str) -> str:
    if "@" in value:
        local, _, domain = value.partition("@")
        return f"{local[:1]}•••@{domain}"
    return f"{value[:4]}•••{value[-2:]}" if len(value) > 7 else "•••"


def mask_changes(values: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if values is None:
        return None
    out: dict[str, Any] = {}
    for k, v in values.items():
        if v is None or isinstance(v, bool):
            out[k] = v
        elif _SECRET_KEYS.search(k):
            out[k] = MASK
        elif _CONTACT_KEYS.search(k):
            out[k] = mask_address(str(v))
        elif isinstance(v, dict):
            out[k] = mask_changes(v)
        else:
            out[k] = v if isinstance(v, (int, str, list)) else str(v)
    return out
