import pytest
from sqlalchemy import text

from app.db.session import session_maker


async def test_get_me(client, user_headers):
    response = await client.get("/api/v1/users/me", headers=user_headers)
    assert response.status_code == 200
    assert response.json()["login"] == "alice"


async def test_update_me(client, user_headers):
    response = await client.patch(
        "/api/v1/users/me", json={"first_name": "Alisa"}, headers=user_headers
    )
    assert response.status_code == 200
    assert response.json()["first_name"] == "Alisa"
    assert response.json()["last_name"] == "Petrov"


@pytest.mark.parametrize(
    "body", [{}, {"first_name": ""}, {"last_name": "x" * 65}]
)
async def test_update_me_validation(client, user_headers, body):
    response = await client.patch(
        "/api/v1/users/me", json=body, headers=user_headers
    )
    assert response.status_code == 422


async def test_deleted_user_token_rejected(client, user_headers):
    async with session_maker() as s:
        await s.execute(text("delete from users where login = 'alice'"))
        await s.commit()
    response = await client.get("/api/v1/users/me", headers=user_headers)
    assert response.status_code == 401
