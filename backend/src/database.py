from collections.abc import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from src.config import settings

# Use StaticPool (single shared connection) for SQLite to avoid lock conflicts
# between the background pipeline task and API request handlers.  WAL mode +
# a generous busy timeout lets readers proceed while the writer holds the DB.
engine = create_async_engine(
    settings.database_url,
    echo=False,
    connect_args={"timeout": 30, "check_same_thread": False},
    poolclass=StaticPool,
)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@event.listens_for(engine.sync_engine, "connect")
def _set_sqlite_pragma(dbapi_conn, _connection_record):
    """Enable WAL mode and set busy timeout for concurrent access.

    WAL (Write-Ahead Logging) allows readers to proceed while a writer holds
    the database. Without this, status polling fails during the Phase 1
    background pipeline because SQLite's default journal mode blocks readers
    during writes.
    """
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.close()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    from src.models import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
