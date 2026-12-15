"""Общие фикстуры: Redis, приложение и HTTP-клиент."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.core.redis import create_redis
from app.main import create_app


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
