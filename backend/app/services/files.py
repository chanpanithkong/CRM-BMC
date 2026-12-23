import hashlib
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import current_tenant
from app.models.integration import StoredFile
from app.services.storage_service import store_object


def safe_cell(value: Any) -> Any:
    """Stop spreadsheet programs from running a cell as a formula."""
    return f"'{value}" if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def new_key(db: AsyncSession, folder: str) -> str:
    return f"{current_tenant(db).hex}/{folder}/{uuid.uuid4().hex}.csv"


async def save_upload(db: AsyncSession, file_name: str, data: bytes) -> StoredFile:
    key = new_key(db, "imports")
    row = StoredFile(
        file_key=key, digest=hashlib.sha256(data).hexdigest(), file_name=file_name[:255], size_bytes=len(data),
        storage_backend=await store_object(key, data, "text/csv"),
    )
    db.add(row)
    return row
