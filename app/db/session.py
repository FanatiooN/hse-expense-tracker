"""Асинхронное подключение к PostgreSQL."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

_settings = get_settings()
_pool_options = (
    {"poolclass": NullPool}
    if _settings.db_null_pool
    else {"pool_pre_ping": True}
)

engine = create_async_engine(_settings.database_url, **_pool_options)
session_maker = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Зависимость FastAPI: сессия БД на время запроса."""
    async with session_maker() as session:
        yield session
