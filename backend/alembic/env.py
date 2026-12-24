import asyncio
import os
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

from app.core.config import get_settings
from app.core.database import Base
import app.models  # noqa: F401
from app.core.crypto import EncryptedString
from app.models.base import UTCDateTime

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url() -> str:
    """Migrations run as the schema owner; the API connects as the restricted crm_app role."""
    return os.environ.get("MIGRATION_DATABASE_URL") or get_settings().DATABASE_URL


def render_item(type_, obj, autogen_context):
    """Write column types as plain SQL types, so old migrations never depend on application code."""
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    if type_ == "type" and isinstance(obj, EncryptedString):
        return "sa.Text()"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


# PostgreSQL applies the row-level security rule before any function it does not know to be safe, and so ignores the search
# indexes. The function behind ILIKE compares two texts and never reports what it read, so it may run first.
# Kept here rather than in a migration because a restored backup does not carry it.
SEARCH_UNDER_RLS = """DO $$ BEGIN
  IF NOT (SELECT proleakproof FROM pg_proc WHERE oid = 'pg_catalog.texticlike(text,text)'::regprocedure) THEN
    ALTER FUNCTION pg_catalog.texticlike(text, text) LEAKPROOF;
  END IF;
EXCEPTION WHEN insufficient_privilege THEN
  RAISE WARNING 'Searches will be slow on large workspaces: the owner role may not mark ILIKE as leakproof';
END $$"""


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, render_item=render_item, compare_type=False)
    with context.begin_transaction():
        context.run_migrations()
        if connection.dialect.name == "postgresql":
            connection.exec_driver_sql(SEARCH_UNDER_RLS)


async def run_async_migrations() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_url()
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
