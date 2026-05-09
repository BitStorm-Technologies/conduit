"""Database connection and session management."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from .config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""

    pass


# Global engine and session factory
_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None


def init_db() -> None:
    """Initialize the database engine and session factory."""
    global _engine, _async_session_factory

    settings = get_settings()

    _engine = create_async_engine(
        settings.database.url,
        pool_size=settings.database.pool_size,
        max_overflow=settings.database.max_overflow,
        echo=settings.database.url.startswith("sqlite"),  # Echo for SQLite debugging
    )

    _async_session_factory = async_sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


def get_engine() -> AsyncEngine:
    """Get the database engine.

    Returns:
        The SQLAlchemy async engine.
    """
    global _engine

    if _engine is None:
        init_db()

    assert _engine is not None  # Engine should be initialized
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Get the session factory.

    Returns:
        The SQLAlchemy async session factory.
    """
    global _async_session_factory

    if _async_session_factory is None:
        init_db()

    assert _async_session_factory is not None  # Session factory should be initialized
    return _async_session_factory


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Get a database session.

    Yields:
        An async database session.
    """
    factory = get_session_factory()
    async with factory() as session:
        yield session


@asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Get a database session as a context manager.

    Yields:
        An async database session.

    Example:
        async with get_db_session() as session:
            await session.execute(...)
    """
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def close_db() -> None:
    """Close the database engine."""
    global _engine, _async_session_factory

    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _async_session_factory = None


__all__ = [
    "AsyncEngine",
    "Base",
    "async_sessionmaker",
    "close_db",
    "get_db_session",
    "get_engine",
    "get_session",
    "get_session_factory",
    "init_db",
]
