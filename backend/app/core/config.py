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

    # Seed material for the Ed25519 signing key, the AES-256-GCM field key and the blind index key.
    JWT_SECRET_KEY: str = DEV_SECRET
    # Set to the old JWT_SECRET_KEY during a rotation so live access tokens keep verifying.
    JWT_PREVIOUS_SECRET_KEY: str = ""
    # Kept apart from the signing secret: changing it makes encrypted columns unreadable.
    DATA_ENCRYPTION_KEY: str = DEV_SECRET

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    SESSION_IDLE_MINUTES: int = 30
    SESSION_ABSOLUTE_HOURS: int = 12
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_LOCK_MINUTES: int = 15
    AUTH_RATE_PER_MINUTE: int = 30
    EXPORT_RATE_PER_MINUTE: int = 10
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
    MAX_IMPORT_BYTES: int = 10 * 1024 * 1024
    MAX_IMPORT_ROWS: int = 10_000
    MINIO_ENDPOINT: str = ""
    MINIO_ACCESS_KEY: str = ""
    MINIO_SECRET_KEY: str = ""

    SEED_DEMO_DATA: bool = True
    ENABLE_BACKGROUND_WORKER: bool = True
    HOUSEKEEPING_INTERVAL_SECONDS: int = 300
    REMINDER_INTERVAL_SECONDS: int = 30

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    def assert_safe(self) -> None:
        """Refuse to start production with the published development secrets or demo accounts."""
        if not self.is_production:
            return
        for name in ("JWT_SECRET_KEY", "DATA_ENCRYPTION_KEY"):
            value = getattr(self, name)
            if value == DEV_SECRET or len(value) < 32 or value.startswith("change_me"):
                raise RuntimeError(f"{name} must be set to a private value of at least 32 characters")
        if self.SEED_DEMO_DATA:
            raise RuntimeError("SEED_DEMO_DATA must be false in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
