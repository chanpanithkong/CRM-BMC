"""Operator commands, run with the database owner's address in MIGRATION_DATABASE_URL:
python -m app.cli create-tenant --slug acme --name "Acme" --city "Phnom Penh" --admin-email a@acme.com
python -m app.cli announce-maintenance --start "2026-12-30 22:00" --minutes 60        local time, 72 hours ahead
python -m app.cli openapi          prints the API description
python -m app.cli reencrypt        rewrites encrypted fields with the newest of FIELD_KEYS; safe to repeat
"""
import argparse
import asyncio
import getpass
import json
import os
import sys
from datetime import datetime

from sqlalchemy import Text, select, type_coerce, update
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

import app.models  # noqa: F401
from app.core.crypto import EncryptedString, decrypt, encrypt, newest_mark
from app.core.database import AsyncSessionLocal, Base, engine
from app.services.maintenance import announce
from app.services.tenants import ProvisioningError, provision


async def create_tenant(a: argparse.Namespace, password: str) -> None:
    async with AsyncSessionLocal() as db:
        tenant = await provision(db, a.slug, a.name, a.branch_code, a.city, a.admin_email, a.admin_name, password)
        print(f"Created workspace '{tenant.slug}'. The administrator sets a new password and an authenticator at first sign-in.")
    await engine.dispose()


async def reencrypt(owner: AsyncEngine, batch: int = 500) -> int:
    """A value that someone changes at the same moment is left alone: it was written with the newest key."""
    done, mark = 0, newest_mark()
    for table in Base.metadata.sorted_tables:
        for column in (c for c in table.c if isinstance(c.type, EncryptedString)):
            raw = type_coerce(column, Text)
            while True:
                async with owner.begin() as db:
                    rows = (await db.execute(select(table.c.id, raw).where(column.is_not(None), ~raw.startswith(mark, autoescape=True)).limit(batch))).all()
                    for id_, old in rows:
                        await db.execute(update(table).where(table.c.id == id_, raw == old).values({column.name: type_coerce(encrypt(decrypt(old)), Text)}))
                done += len(rows)
                if not rows:
                    break
    return done


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("reencrypt")
    commands.add_parser("openapi")
    notice = commands.add_parser("announce-maintenance")
    notice.add_argument("--start", required=True, type=datetime.fromisoformat)
    notice.add_argument("--minutes", required=True, type=int)
    notice.add_argument("--urgent", action="store_true")
    cmd = commands.add_parser("create-tenant")
    for name, default in (("slug", None), ("name", None), ("city", None), ("admin-email", None), ("admin-name", "Administrator"), ("branch-code", "HQ")):
        cmd.add_argument(f"--{name}", required=default is None, default=default)
    args = parser.parse_args()
    if args.command == "reencrypt":
        owner = create_async_engine(os.environ["MIGRATION_DATABASE_URL"])
        print(f"Rewrote {asyncio.run(reencrypt(owner))} values. Older keys can leave FIELD_KEYS once no backup you may need was made with them.")
        return
    if args.command == "openapi":
        from app.main import app as api
        print(json.dumps(api.openapi(), indent=1, sort_keys=True))
        return
    if args.command == "announce-maintenance":
        try:
            print(f"Told {asyncio.run(announce(args.start, args.minutes, args.urgent))} people.")
        except ValueError as exc:
            sys.exit(f"Not announced: {exc}")
        return
    # Asked for, not an argument: arguments show up in shell history and process lists.
    password = getpass.getpass("Temporary administrator password: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n")
    try:
        asyncio.run(create_tenant(args, password))
    except ProvisioningError as exc:
        sys.exit(f"Not created: {exc}")


if __name__ == "__main__":
    main()
