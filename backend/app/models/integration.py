"""M11 Integration: file imports, connectors, outbox and receipts."""
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedString
from app.core.database import Base
from app.models.base import DocMixin, JSONType, LedgerMixin, MasterMixin, UTCDateTime, fk, utc_now


class StoredFile(Base, MasterMixin):
    """An uploaded file, referenced elsewhere only by its opaque key."""

    __tablename__ = "stored_files"

    file_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    digest: Mapped[str] = mapped_column(String(64), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_backend: Mapped[str] = mapped_column(String(20), nullable=False)


class Import(Base, DocMixin):
    __tablename__ = "imports"
    __table_args__ = (
        UniqueConstraint("tenant_id", "doc_no", name="uq_imports_doc_no"),
        UniqueConstraint("tenant_id", "file_key", name="uq_imports_file_key"),
    )

    file_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    digest: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), default="CONTACTS", server_default="CONTACTS", nullable=False)  # CONTACTS, DEALS, AGREEMENTS, CONSENT
    mapping: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    # Control totals (Appendix L): what the source system says, and what the valid rows add up to. Keys: rows, USD, KHR.
    expected: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    totals: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    total_rows: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    valid_rows: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    inserted_rows: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class ImportRow(Base, MasterMixin):
    __tablename__ = "import_rows"
    __table_args__ = (UniqueConstraint("import_id", "row_no", name="uq_import_rows_row_no"),)

    import_id: Mapped[uuid.UUID] = fk("imports.id", nullable=False, ondelete="CASCADE")
    row_no: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 = first row under the header
    error_code: Mapped[str] = mapped_column(String(255), nullable=False)  # "OK" when valid
    raw_ref: Mapped[str] = mapped_column(String(255), nullable=False)  # pointer; never the row's personal data


class ImportedRecord(Base, MasterMixin):
    """The source system's own key of an imported deal, agreement or consent. It makes a file safe to load twice. Contacts carry theirs."""

    __tablename__ = "imported_records"
    __table_args__ = (UniqueConstraint("tenant_id", "kind", "source", "source_key", name="uq_imported_records_key"),)

    import_id: Mapped[Optional[uuid.UUID]] = fk("imports.id", nullable=True, ondelete="SET NULL")
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    source: Mapped[str] = mapped_column(String(255), nullable=False)
    source_key: Mapped[str] = mapped_column(String(255), nullable=False)
    record_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)  # null: consent the source did not know


class Connector(Base, MasterMixin):
    __tablename__ = "connectors"

    provider: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(20), default="OTHER", server_default="OTHER", nullable=False)  # BILLING receives won deals (INT-03); ENQUIRIES and MESSAGES report to us
    secret_ref: Mapped[str] = mapped_column(EncryptedString, nullable=False)
    endpoint_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)  # where events are sent
    signing_secret: Mapped[Optional[str]] = mapped_column(EncryptedString, nullable=True)  # signs both directions (INT-05)
    source_id: Mapped[Optional[uuid.UUID]] = fk("sources.id", nullable=True)  # the source of leads that arrive here (INT-01)


class OutboxEvent(Base, MasterMixin):
    __tablename__ = "outbox"
    __table_args__ = (UniqueConstraint("connector_id", "event_key", name="uq_outbox_event_key"),)

    connector_id: Mapped[uuid.UUID] = fk("connectors.id", nullable=False)
    event_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    payload_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    last_error: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class Receipt(Base, LedgerMixin):
    __tablename__ = "receipts"
    __table_args__ = (UniqueConstraint("connector_id", "event_key", name="uq_receipts_event_key"),)

    connector_id: Mapped[uuid.UUID] = fk("connectors.id", nullable=False)
    event_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    received: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
