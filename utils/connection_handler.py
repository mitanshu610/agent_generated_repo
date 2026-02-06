# =============================================================================
# utils/connection_handler.py
# =============================================================================
"""
Database connection handler for async session management.

CRITICAL: Sessions MUST be short-lived. Never hold a session across
async external calls (LLM, HTTP, message queues).

Usage:
    async with get_connection_handler_for_app() as connection_handler:
        dao = MyDAO(connection_handler.session)
        record = await dao.create(data)
        await connection_handler.session_commit()
"""
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from config.settings import loaded_config
from config.logging import get_logger


logger = get_logger(__name__)


# =============================================================================
# Global Engine and Session Factory
# =============================================================================

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None


def get_engine() -> AsyncEngine:
    """Get or create the async database engine."""
    global _engine
    if _engine is None:
        _engine = create_async_engine(
            loaded_config.database_url,
            echo=loaded_config.debug and loaded_config.is_local,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
        )
        logger.info("database_engine_created", url=loaded_config.database_url[:50])
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Get or create the session factory."""
    global _session_factory
    if _session_factory is None:
        engine = get_engine()
        _session_factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        logger.info("session_factory_created")
    return _session_factory


async def close_engine() -> None:
    """Close the database engine on shutdown."""
    global _engine, _session_factory
    if _engine:
        await _engine.dispose()
        _engine = None
        _session_factory = None
        logger.info("database_engine_closed")


# =============================================================================
# Connection Handler
# =============================================================================

class ConnectionHandler:
    """
    Database connection handler with session management.

    Use as async context manager for automatic cleanup.
    """

    def __init__(self, session: AsyncSession):
        """
        Initialize with an async session.

        Args:
            session: SQLAlchemy async session
        """
        self._session = session

    @property
    def session(self) -> AsyncSession:
        """Get the database session."""
        return self._session

    async def session_commit(self) -> None:
        """Commit the current transaction."""
        await self._session.commit()

    async def session_rollback(self) -> None:
        """Rollback the current transaction."""
        await self._session.rollback()

    async def close(self) -> None:
        """Close the session."""
        await self._session.close()


# =============================================================================
# Context Manager Factory
# =============================================================================

@asynccontextmanager
async def get_connection_handler_for_app() -> AsyncGenerator[ConnectionHandler, None]:
    """
    Get a connection handler as an async context manager.

    CRITICAL: Each database operation should use a separate context.
    Do NOT hold sessions across async external calls.

    Usage:
        async with get_connection_handler_for_app() as connection_handler:
            dao = MyDAO(connection_handler.session)
            record = await dao.get_by_id(record_id)
            await connection_handler.session_commit()

    Yields:
        ConnectionHandler with active session
    """
    factory = get_session_factory()
    session = factory()

    try:
        handler = ConnectionHandler(session)
        yield handler
    except Exception as e:
        await session.rollback()
        logger.error(
            "session_error",
            error=str(e),
            error_type=type(e).__name__
        )
        raise
    finally:
        await session.close()


# =============================================================================
# FastAPI Dependency (for request-scoped sessions)
# =============================================================================

async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency for request-scoped database sessions.

    Usage in views:
        async def my_view(session: AsyncSession = Depends(get_db_session)):
            dao = MyDAO(session)
            ...

    Note: Prefer get_connection_handler_for_app for non-view code.
    """
    factory = get_session_factory()
    session = factory()

    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()
