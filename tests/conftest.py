"""Общие фикстуры: миграции, очистка БД и Redis, приложение и HTTP-клиент."""

from collections.abc import AsyncIterator

import pytest
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from alembic import command
from app.core.config import get_settings
from app.core.redis import create_redis
from app.db.session import session_maker
from app.main import create_app

# TRUNCATE ... CASCADE задел бы системные категории (FK на users), поэтому DELETE по порядку.
CLEANUP = [
    "delete from notifications",
    "delete from regular_payments",
    "delete from transactions",
    "delete from group_members",
    "delete from groups",
    "delete from categories where user_id is not null",
    "delete from users",
]


@pytest.fixture(scope="session", autouse=True)
def migrated_db() -> None:
    """Один раз применяет миграции к тестовой базе (проверяет и сами миграции)."""
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
async def clean_db() -> AsyncIterator[None]:
    """После каждого теста удаляет данные, системные категории остаются."""
    yield
    async with session_maker() as session:
        for statement in CLEANUP:
            await session.execute(text(statement))
        await session.commit()


@pytest.fixture
async def redis():
    """Чистая тестовая база Redis."""
    client = create_redis(get_settings().redis_url)
    await client.flushdb()
    yield client
    await client.flushdb()
    await client.aclose()


@pytest.fixture
def app(redis):
    """Приложение с тестовым Redis (lifespan в ASGITransport не запускается)."""
    application = create_app()
    application.state.redis = redis
    return application


@pytest.fixture
async def client(app) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
