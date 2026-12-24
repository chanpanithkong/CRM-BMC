"""Operator commands, run with the database owner's address in MIGRATION_DATABASE_URL:
python -m app.cli create-tenant --slug acme --name "Acme" --city "Phnom Penh" --admin-email a@acme.com
python -m app.cli reset-password --slug acme --email a@acme.com       new temporary password, when no administrator can give one
python -m app.cli announce-maintenance --start "2026-12-30 22:00" --minutes 60        local time, 72 hours ahead
python -m app.cli request-support --slug acme --operator you@company.com --reason "Ticket 12: ..."    asks its administrator
python -m app.cli open-support --slug acme --operator you@company.com       prints the one-time link, once approved
python -m app.cli copy-tenant --slug acme      copies one workspace into the migrated, empty database at TARGET_DATABASE_URL (RUNBOOK)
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
from app.core.config import get_settings
from app.core.crypto import EncryptedString, decrypt, encrypt, newest_mark
from app.core.database import AsyncSessionLocal, Base, engine
from app.services.maintenance import announce
from app.services.relocate import RelocationError, copy_workspace
from app.services.support_access import SupportError, request, sign_in_link
from app.services.tenants import ProvisioningError, provision, reset_password


async def create_tenant(a: argparse.Namespace, password: str) -> None:
    async with AsyncSessionLocal() as db:
        tenant = await provision(db, a.slug, a.name, a.branch_code, a.city, a.admin_email, a.admin_name, password)
        print(f"Created workspace '{tenant.slug}'. The administrator sets a new password and an authenticator at first sign-in.")
    await engine.dispose()


async def new_password(a: argparse.Namespace, password: str) -> None:
    async with AsyncSessionLocal() as db:
        await reset_password(db, a.slug, a.email, password)
        print(f"Done. The password works for {get_settings().TEMPORARY_PASSWORD_DAYS} days and must be changed at the first sign-in.")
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
    commands.add_parser("copy-tenant").add_argument("--slug", required=True)
    for name in ("request-support", "open-support"):
        access = commands.add_parser(name)
        access.add_argument("--slug", required=True)
        access.add_argument("--operator", required=True)
        if name == "request-support":
            access.add_argument("--reason", required=True)
    reset = commands.add_parser("reset-password")
    reset.add_argument("--slug", required=True)
    reset.add_argument("--email", required=True)
    cmd = commands.add_parser("create-tenant")
    for name, default in (("slug", None), ("name", None), ("city", None), ("admin-email", None), ("admin-name", "Administrator"), ("branch-code", "HQ")):
        cmd.add_argument(f"--{name}", required=default is None, default=default)
    args = parser.parse_args()
    if args.command == "reencrypt":
        owner = create_async_engine(os.environ["MIGRATION_DATABASE_URL"])
        print(f"Rewrote {asyncio.run(reencrypt(owner))} values. Older keys can leave FIELD_KEYS once no backup you may need was made with them.")
        return
    if args.command == "copy-tenant":
        source, target = (create_async_engine(os.environ[name]) for name in ("MIGRATION_DATABASE_URL", "TARGET_DATABASE_URL"))
        try:
            tenant_id, rows = asyncio.run(copy_workspace(source, target, args.slug))
        except RelocationError as exc:
            sys.exit(f"Not copied: {exc}")
        print(f'Copied and compared {rows} rows. Now set TENANT_DATABASES={{"{tenant_id}": "<address for crm_app>"}} and restart.')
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
    if args.command in ("request-support", "open-support"):
        try:
            if args.command == "open-support":
                print(asyncio.run(sign_in_link(args.slug, args.operator)))
            else:
                asyncio.run(request(args.slug, args.operator, args.reason))
                print("Asked. Run open-support after the workspace's administrator has approved it.")
        except SupportError as exc:
            sys.exit(f"Not possible: {exc}")
        return
    # Asked for, not an argument: arguments show up in shell history and process lists.
    password = getpass.getpass("Temporary password: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n")
    try:
        asyncio.run(new_password(args, password) if args.command == "reset-password" else create_tenant(args, password))
    except ProvisioningError as exc:
        sys.exit(f"Not done: {exc}")


if __name__ == "__main__":
    main()
