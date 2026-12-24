import json
import uuid
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "crm_dev_only_secret_change_in_production_min_32_chars"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "Customer Relationship Management"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"  # development | test | production
    TZ: str = "Asia/Phnom_Penh"

    # SQLite for zero-config development and tests; PostgreSQL (with row-level security) elsewhere.
    DATABASE_URL: str = "sqlite+aiosqlite:///./crm_dev.db"
    # Workspaces with a database of their own (NFR-18): {"<workspace id>": "postgresql+asyncpg://..."}. All others share DATABASE_URL.
    TENANT_DATABASES: str = ""

    # Seed material for the Ed25519 signing key, the AES-256-GCM field key and the blind index key.
    JWT_SECRET_KEY: str = DEV_SECRET
    # Set to the old JWT_SECRET_KEY during a rotation so live access tokens keep verifying.
    JWT_PREVIOUS_SECRET_KEY: str = ""
    # Kept apart from the signing secret: changing it makes encrypted columns unreadable.
    DATA_ENCRYPTION_KEY: str = DEV_SECRET
    FIELD_KEYS: str = ""  # comma-separated, newest first; see docs/RUNBOOK.md

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    SESSION_IDLE_MINUTES: int = 30
    SESSION_ABSOLUTE_HOURS: int = 12
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_LOCK_MINUTES: int = 15
    AUTH_RATE_PER_MINUTE: int = 30
    EXPORT_RATE_PER_MINUTE: int = 10
    USER_RATE_PER_MINUTE: int = 300
    # Shared counters for several API processes. Empty: counted in this process only.
    REDIS_URL: str = ""
    # Signing in once more ends the oldest session. 0: no limit.
    MAX_SESSIONS_PER_USER: int = 5
    # A password chosen by an administrator must be replaced by the person within this time.
    TEMPORARY_PASSWORD_DAYS: int = 7
    # An export with at least this many rows alerts the administrators.
    EXPORT_ALERT_ROWS: int = 1000
    # Only enable behind a proxy that overwrites X-Real-IP; otherwise clients could spoof their address.
    TRUST_PROXY_HEADERS: bool = False
    # Must be true wherever the app is served over HTTPS (every production deployment).
    COOKIE_SECURE: bool = False

    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3100",
        "http://127.0.0.1:3100",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ]

    UPLOAD_DIR: str = "./uploads"
    LOG_DIR: str = ""  # also keep the log as one file per day here, for the retention of SEC-29
    MAX_IMPORT_BYTES: int = 10 * 1024 * 1024
    MAX_IMPORT_ROWS: int = 10_000
    MINIO_ENDPOINT: str = ""
    MINIO_ACCESS_KEY: str = ""
    MINIO_SECRET_KEY: str = ""
    # Virus scanner (clamd) that checks every upload. When set, nothing is accepted unscanned.
    CLAMAV_HOST: str = ""
    CLAMAV_PORT: int = 3310

    # Hosts inside your own network that connectors may call, also over plain http. All others must be public and use https.
    CONNECTOR_PRIVATE_HOSTS: List[str] = []
    QUOTE_LINK_DAYS: int = 7

    # Where customers open the links in messages: the address of the website.
    PUBLIC_URL: str = "http://localhost:3100"
    # off: messages wait | simulate: nothing leaves this computer | smtp: any mail service. Empty: simulate in development, else off.
    MESSAGE_TRANSPORT: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_STARTTLS: bool = True

    SEED_DEMO_DATA: bool = True
    ENABLE_BACKGROUND_WORKER: bool = True
    HOUSEKEEPING_INTERVAL_SECONDS: int = 300
    REMINDER_INTERVAL_SECONDS: int = 30

    @property
    def tenant_databases(self) -> dict[uuid.UUID, str]:
        return {uuid.UUID(k): v for k, v in json.loads(self.TENANT_DATABASES or "{}").items()}

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    def assert_safe(self) -> None:
        """Refuse to start production with the published development secrets, demo accounts or pretended delivery."""
        if self.MESSAGE_TRANSPORT not in ("", "off", "simulate", "smtp"):
            raise RuntimeError("MESSAGE_TRANSPORT must be off, simulate or smtp")
        if self.MESSAGE_TRANSPORT == "smtp" and not (self.SMTP_HOST and self.SMTP_FROM):
            raise RuntimeError("SMTP_HOST and SMTP_FROM must be set to send email")
        if not self.is_production:
            return
        for name in ("JWT_SECRET_KEY", "DATA_ENCRYPTION_KEY"):
            value = getattr(self, name)
            if value == DEV_SECRET or len(value) < 32 or value.startswith("change_me"):
                raise RuntimeError(f"{name} must be set to a private value of at least 32 characters")
        if self.SEED_DEMO_DATA:
            raise RuntimeError("SEED_DEMO_DATA must be false in production")
        if self.MESSAGE_TRANSPORT == "simulate":
            raise RuntimeError("MESSAGE_TRANSPORT=simulate only pretends to send; use smtp or off in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
