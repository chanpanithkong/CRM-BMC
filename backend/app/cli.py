"""Operator commands: python -m app.cli create-tenant --slug acme --name "Acme" --city "Phnom Penh" --admin-email a@acme.com"""
import argparse
import asyncio
import getpass
import sys

import app.models  # noqa: F401
from app.core.database import AsyncSessionLocal, engine
from app.services.tenants import ProvisioningError, provision


async def create_tenant(a: argparse.Namespace, password: str) -> None:
    async with AsyncSessionLocal() as db:
        tenant = await provision(db, a.slug, a.name, a.branch_code, a.city, a.admin_email, a.admin_name, password)
        print(f"Created workspace '{tenant.slug}'. The administrator sets a new password and an authenticator at first sign-in.")
    await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    cmd = parser.add_subparsers(dest="command", required=True).add_parser("create-tenant")
    for name, default in (("slug", None), ("name", None), ("city", None), ("admin-email", None), ("admin-name", "Administrator"), ("branch-code", "HQ")):
        cmd.add_argument(f"--{name}", required=default is None, default=default)
    args = parser.parse_args()
    # Asked for, not an argument: arguments show up in shell history and process lists.
    password = getpass.getpass("Temporary administrator password: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n")
    try:
        asyncio.run(create_tenant(args, password))
    except ProvisioningError as exc:
        sys.exit(f"Not created: {exc}")


if __name__ == "__main__":
    main()
