"""Общие фикстуры: миграции, очистка БД и Redis, приложение, клиент."""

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

# TRUNCATE ... CASCADE задел бы системные категории (FK на users),
# поэтому DELETE по порядку.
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
    """Применяет миграции к тестовой базе, заодно проверяя их."""
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
async def clean_db() -> AsyncIterator[None]:
    """После теста удаляет данные, системные категории остаются."""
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
    """Приложение с тестовым Redis.

    lifespan в ASGITransport не запускается, поэтому Redis задаём сами.
    """
    application = create_app()
    application.state.redis = redis
    application.state.llm = None
    return application


@pytest.fixture
async def client(app) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


PASSWORD = "secret123"


async def login(
    client: AsyncClient, login_: str, password: str = PASSWORD
) -> dict:
    """Возвращает ответ /auth/login (пару токенов)."""
    response = await client.post(
        "/api/v1/auth/login", data={"username": login_, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()


async def register_and_login(
    client: AsyncClient, login_: str
) -> dict[str, str]:
    """Регистрирует пользователя и возвращает заголовки авторизации."""
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "first_name": "Ivan",
            "last_name": "Petrov",
            "login": login_,
            "password": PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    tokens = await login(client, login_)
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
async def user_headers(client) -> dict[str, str]:
    return await register_and_login(client, "alice")


@pytest.fixture
async def other_headers(client) -> dict[str, str]:
    return await register_and_login(client, "bob")


async def category_id(client: AsyncClient, headers: dict, name: str) -> int:
    """id категории по имени (системной или своей)."""
    items = (await client.get("/api/v1/categories", headers=headers)).json()
    return next(c["id"] for c in items if c["name"] == name)


async def add_transaction(
    client: AsyncClient,
    headers: dict,
    amount: str = "100.00",
    day: str = "2026-03-10",
    category: str = "Продукты",
    title: str = "Покупка",
    group_id: int | None = None,
) -> dict:
    """Создаёт транзакцию через API и возвращает её."""
    body = {
        "title": title,
        "amount": amount,
        "date": day,
        "category_id": await category_id(client, headers, category),
        "group_id": group_id,
    }
    response = await client.post(
        "/api/v1/transactions", json=body, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_shared_group(
    client: AsyncClient, owner: dict, member_login: str
) -> int:
    """Группа owner с участником member_login; возвращает id."""
    group = (
        await client.post(
            "/api/v1/groups", json={"name": "Семья"}, headers=owner
        )
    ).json()
    await client.post(
        f"/api/v1/groups/{group['id']}/members",
        json={"login": member_login},
        headers=owner,
    )
    return group["id"]
