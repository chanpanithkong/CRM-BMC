"""M02 Accounts, plus the two later-phase tables that Phase 1 rules already depend on."""
import uuid
from datetime import date
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, Date, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedString
from app.core.database import Base
from app.models.base import LedgerMixin, MasterMixin, fk


class Account(Base, MasterMixin):
    __tablename__ = "accounts"

    legal_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    owner_id: Mapped[uuid.UUID] = fk("users.id", nullable=False)
    province: Mapped[str] = mapped_column(String(255), nullable=False)


class Site(Base, MasterMixin):
    __tablename__ = "sites"

    account_id: Mapped[uuid.UUID] = fk("accounts.id", nullable=False)
    street: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(255), nullable=False)


class Contact(Base, MasterMixin):
    __tablename__ = "contacts"
    __table_args__ = (UniqueConstraint("tenant_id", "external_source", "external_key", name="uq_contacts_external_key"),)

    account_id: Mapped[uuid.UUID] = fk("accounts.id", nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(255), nullable=False)
    # Set when the contact was retired by a merge; readers are redirected to the survivor.
    merged_into_id: Mapped[Optional[uuid.UUID]] = fk("contacts.id", nullable=True)
    # Stable key from the source system: what makes an import safe to replay.
    external_source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    external_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    import_id: Mapped[Optional[uuid.UUID]] = fk("imports.id", nullable=True, ondelete="SET NULL")


class Channel(Base, MasterMixin):
    __tablename__ = "channels"

    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    medium: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str] = mapped_column(EncryptedString, nullable=False)  # normalized
    address_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    original_input: Mapped[str] = mapped_column(EncryptedString, nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False)


class Merge(Base, LedgerMixin):
    __tablename__ = "merges"

    survivor_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    retired_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)


class Call(Base, LedgerMixin):
    """M05 ledger; its endpoints are in api/v1/activities.py."""

    __tablename__ = "calls"
    __table_args__ = (CheckConstraint("duration_seconds >= 0", name="ck_calls_duration"),)

    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    outcome: Mapped[str] = mapped_column(String(255), nullable=False)


class Hold(Base, MasterMixin):
    """M07 table (Phase 3 screens). Present now because retention must skip held contacts."""

    __tablename__ = "holds"

    contact_id: Mapped[uuid.UUID] = fk("contacts.id", nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    review_on: Mapped[date] = mapped_column(Date, nullable=False)
