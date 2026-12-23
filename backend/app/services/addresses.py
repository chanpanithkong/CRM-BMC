"""Normalize and validate contact channel addresses (VR-05, LOC-05)."""
import re
from typing import Optional

from app.services.auth import EMAIL

MEDIA = ("email", "phone", "telegram")


class AddressError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def normalize(medium: str, raw: str, country: Optional[str] = None) -> str:
    text = raw.strip()
    if medium == "email":
        if not EMAIL.match(text):
            raise AddressError("INVALID_EMAIL", "Enter a valid email address")
        local, _, domain = text.rpartition("@")
        return f"{local}@{domain.lower()}"
    if medium == "phone":
        digits = re.sub(r"[\s().-]", "", text)
        if digits.startswith("0"):
            if country != "KH":
                raise AddressError("COUNTRY_REQUIRED", "Select the country, or enter the number with its + country code")
            digits = "+855" + digits[1:]
        pattern = r"^\+855[1-9]\d{7,8}$" if digits.startswith("+855") else r"^\+[1-9]\d{6,14}$"
        if not re.match(pattern, digits):
            raise AddressError("INVALID_PHONE", "Enter a valid phone number")
        return digits
    if medium == "telegram":
        handle = "@" + text.lstrip("@").lower()
        if not re.match(r"^@[a-z][a-z0-9_]{4,31}$", handle):
            raise AddressError("INVALID_TELEGRAM", "Enter a valid Telegram username")
        return handle
    raise AddressError("INVALID_MEDIUM", f"Use one of: {', '.join(MEDIA)}")


def index_form(medium: str, normalized: str) -> str:
    return f"{medium}:{normalized.lower()}"
