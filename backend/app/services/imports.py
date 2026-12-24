"""File import: parse, dry-run validation and replay-safe commit (BR-INT-01, BR-INT-02, INT-04, Appendix L). Contacts are here, the rest in migration.py."""
import csv
import hashlib
import io
import uuid
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import blind_index
from app.core.exceptions import conflict, unprocessable
from app.models.access import User
from app.models.accounts import Account, Channel, Contact
from app.models.integration import Import, ImportRow, StoredFile
from app.services import addresses, migration
from app.services.lookup import eligible_sellers
from app.services.migration import Checked
from app.services.storage_service import load_object

# kind: required columns, optional columns
FIELDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "CONTACTS": (("source_key", "account_name", "full_name"), ("preferred_language", "email", "phone", "country", "province", "owner_email")),
    **migration.FIELDS,
}
COLUMNS = frozenset(c for required, optional in FIELDS.values() for c in required + optional)
OK = migration.OK


def _bad_file(message: str) -> Exception:
    return unprocessable("INVALID_FILE", message, "ឯកសារមិនត្រឹមត្រូវ")


def parse(data: bytes, mapping: dict[str, str], required: tuple[str, ...]) -> tuple[list[str], list[dict[str, str]]]:
    """Return the original header and rows. List position + 1 is the row number shown to users."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise _bad_file("The file must be a UTF-8 CSV")
    if "\x00" in text:
        raise _bad_file("The file is not a CSV")
    try:
        reader = csv.DictReader(io.StringIO(text, newline=""), restkey="_extra", restval="", strict=True)
        header = [h.strip() for h in reader.fieldnames or []]
        if len(set(header)) != len(header):
            raise _bad_file("Two columns have the same heading")
        reader.fieldnames = header
        missing = [c for c in required if mapping.get(c, c) not in header]
        if missing:
            raise _bad_file(f"Missing columns: {', '.join(mapping.get(c, c) for c in missing)}")
        rows = []
        for row in reader:
            rows.append(row)
            if len(rows) > get_settings().MAX_IMPORT_ROWS:
                raise _bad_file(f"A file may hold at most {get_settings().MAX_IMPORT_ROWS:,} rows")
    except csv.Error as exc:
        raise _bad_file(f"The CSV is malformed: {exc}")
    if not rows:
        raise _bad_file("The file has no data rows")
    return header, rows


async def load_rows(db: AsyncSession, imp: Import) -> tuple[list[str], list[dict[str, str]]]:
    stored = (await db.execute(select(StoredFile).where(StoredFile.file_key == imp.file_key))).scalar_one()
    data = await load_object(stored.file_key, stored.storage_backend)
    if data is None:
        raise conflict("FILE_UNAVAILABLE", "The uploaded file is no longer available")
    if hashlib.sha256(data).hexdigest() != imp.digest:
        raise conflict("FILE_CHANGED", "The stored file no longer matches its digest")
    return parse(data, imp.mapping, FIELDS[imp.kind][0])


async def check_rows(db: AsyncSession, imp: Import, rows: list[dict[str, str]]) -> list[Checked]:
    """Classify every row. Reads only: no business record is written here (BR-INT-02)."""
    required, optional = FIELDS[imp.kind]
    checked = [Checked(no, values={k: (raw.get(imp.mapping.get(k, k)) or "").strip() for k in required + optional}) for no, raw in enumerate(rows, start=1)]
    for c, raw in zip(checked, rows):
        c.code = _shape(c.values, raw, required)
    await (_check_contacts if imp.kind == "CONTACTS" else migration.check)(db, imp, checked)
    return checked


def _shape(v: dict[str, str], raw: dict[str, str], required: tuple[str, ...]) -> str:
    if "_extra" in raw:
        return "TOO_MANY_COLUMNS"
    for name in required:
        if not v[name]:
            return f"MISSING_{name.upper()}"
    return "VALUE_TOO_LONG" if any(len(x) > 255 for x in v.values()) else OK


async def insert_rows(db: AsyncSession, imp: Import, checked: list[Checked], user_id: uuid.UUID) -> int:
    """Everything or nothing: the caller's transaction ends without a trace when a control total differs."""
    good = [c for c in checked if c.code == OK]
    if imp.kind == "CONTACTS":
        inserted = await insert_contacts(db, imp, good)
        landed = {"rows": str((await db.execute(select(func.count(Contact.id)).where(Contact.import_id == imp.id))).scalar_one())}
    else:
        inserted = await migration.insert(db, imp, good, user_id)
        landed = await migration.landed(db, imp)
    if landed != imp.totals:
        raise conflict("CONTROL_TOTALS_DIFFER", "The saved records do not add up to the file. Nothing was imported.")
    return inserted


async def _check_contacts(db: AsyncSession, imp: Import, checked: list[Checked]) -> None:
    known_keys = set((await db.execute(select(Contact.external_key).where(Contact.external_source == imp.source))).scalars())
    known_hashes = set((await db.execute(select(Channel.address_hash))).scalars())
    accounts: dict[str, int] = {}
    for name, count in (await db.execute(select(func.lower(Account.legal_name), func.count(Account.id)).group_by(func.lower(Account.legal_name)))).all():
        accounts[name] = count
    sellers = {u.login_email for u in (await db.execute(eligible_sellers())).scalars()}

    file_keys: set[str] = set()
    file_hashes: set[str] = set()
    for c in (c for c in checked if c.code == OK):
        c.code = _check(c, known_keys, known_hashes, accounts, sellers, file_keys, file_hashes)
        if c.code == OK:
            v = c.values
            file_keys.add(v["source_key"])
            file_hashes.update(ch[3] for ch in c.channels)
            accounts.setdefault(v["account_name"].lower(), 1)  # created by this row on commit


def _check(c: Checked, known_keys: set[Any], known_hashes: set[str], accounts: dict[str, int], sellers: set[str], file_keys: set[str], file_hashes: set[str]) -> str:
    v = c.values
    v["preferred_language"] = v["preferred_language"].lower() or "km"
    if v["preferred_language"] not in ("en", "km"):
        return "INVALID_LANGUAGE"
    for medium in ("email", "phone"):
        if v[medium]:
            try:
                address = addresses.normalize(medium, v[medium], v["country"].upper() or None)
            except addresses.AddressError as exc:
                return exc.code
            c.channels.append((medium, address, v[medium], blind_index(addresses.index_form(medium, address))))
    if v["source_key"] in file_keys:
        return "DUPLICATE_IN_FILE"
    if v["source_key"] in known_keys:
        return "DUPLICATE_SOURCE_KEY"
    hashes = {ch[3] for ch in c.channels}
    if hashes & file_hashes:
        return "DUPLICATE_IN_FILE"
    if hashes & known_hashes:
        return "DUPLICATE_CHANNEL"
    matches = accounts.get(v["account_name"].lower(), 0)
    if matches > 1:
        return "AMBIGUOUS_ACCOUNT"
    if matches == 0:  # the row must carry what a new account needs
        if not v["province"]:
            return "MISSING_PROVINCE"
        if v["owner_email"].lower() not in sellers:
            return "INELIGIBLE_OWNER"
    return OK


async def store_results(db: AsyncSession, imp: Import, checked: list[Checked]) -> None:
    existing = {r.row_no: r for r in (await db.execute(select(ImportRow).where(ImportRow.import_id == imp.id))).scalars()}
    for c in checked:
        if c.row_no in existing:
            existing[c.row_no].error_code = c.code
        else:
            db.add(ImportRow(import_id=imp.id, row_no=c.row_no, error_code=c.code, raw_ref=f"{imp.doc_no}#row={c.row_no}"))
    imp.total_rows, imp.valid_rows = len(checked), sum(c.code == OK for c in checked)
    imp.totals = migration.totals(imp.kind, checked)


async def insert_contacts(db: AsyncSession, imp: Import, checked: list[Checked]) -> int:
    accounts = {a.legal_name.lower(): a for a in (await db.execute(select(Account))).scalars()}
    owners: dict[str, Any] = {u.login_email: u.id for u in (await db.execute(select(User))).scalars()}
    inserted = 0
    for c in checked:
        v = c.values
        account: Optional[Account] = accounts.get(v["account_name"].lower())
        if account is None:
            account = Account(legal_name=v["account_name"], owner_id=owners[v["owner_email"].lower()], province=v["province"])
            db.add(account)
            await db.flush()
            accounts[v["account_name"].lower()] = account
        contact = Contact(
            account_id=account.id, full_name=v["full_name"], preferred_language=v["preferred_language"],
            external_source=imp.source, external_key=v["source_key"], import_id=imp.id,
        )
        db.add(contact)
        await db.flush()
        # Imported destinations stay pending until ownership is proven.
        db.add_all(Channel(contact_id=contact.id, medium=m, address=a, original_input=o, address_hash=h, verified=False) for m, a, o, h in c.channels)
        inserted += 1
    return inserted
