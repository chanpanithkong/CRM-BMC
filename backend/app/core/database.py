import uuid
from typing import Any, AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy import event

from app.core.config import get_settings

settings = get_settings()


def connect(url: str) -> AsyncEngine:
    if not url.startswith("sqlite"):
        return create_async_engine(url, pool_pre_ping=True)
    made = create_async_engine(url, pool_pre_ping=True, connect_args={"check_same_thread": False})

    # SQLite checks foreign keys only when asked; PostgreSQL always does.
    @event.listens_for(made.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return made


engine = connect(settings.DATABASE_URL)
# NFR-18: a large workspace may have its own database. The shared one still lists every workspace, for sign-in.
dedicated: dict[uuid.UUID, AsyncEngine] = {id_: connect(url) for id_, url in settings.tenant_databases.items()}


class ScopedSession(Session):
    """Synchronous session behind AsyncSession; app.core.tenancy attaches tenant filters to it."""

    def get_bind(self, mapper: Any = None, **kw: Any) -> Any:
        """Once the session knows its workspace, it talks to that workspace's database."""
        own = dedicated.get(self.info.get("tenant_id"))  # type: ignore[arg-type]
        return own.sync_engine if own else super().get_bind(mapper, **kw)


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    sync_session_class=ScopedSession,
    expire_on_commit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
