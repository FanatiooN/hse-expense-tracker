import pytest

from tests.conftest import PASSWORD, login, register_and_login

REGISTER = "/api/v1/auth/register"
VALID = {
    "first_name": "Ivan",
    "last_name": "Petrov",
    "login": "ivan",
    "password": PASSWORD,
}


async def test_register(client):
    response = await client.post(REGISTER, json=VALID)
    assert response.status_code == 201
    body = response.json()
    assert body["login"] == "ivan"
    assert "password" not in body and "password_hash" not in body


async def test_register_duplicate_login(client):
    await client.post(REGISTER, json=VALID)
    response = await client.post(REGISTER, json=VALID)
    assert response.status_code == 409


@pytest.mark.parametrize(
    "patch",
    [
        {"login": "ab"},
        {"login": "bad login"},
        {"login": "x" * 33},
        {"password": "short1"},
        {"password": "onlyletters"},
        {"password": "12345678"},
        {"first_name": "   "},
        {"last_name": "x" * 65},
    ],
)
async def test_register_validation(client, patch):
    response = await client.post(REGISTER, json=VALID | patch)
    assert response.status_code == 422


async def test_login_and_wrong_credentials(client):
    await client.post(REGISTER, json=VALID)
    tokens = await login(client, "ivan")
    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"] and tokens["refresh_token"]

    bad = await client.post(
        "/api/v1/auth/login", data={"username": "ivan", "password": "x1"}
    )
    assert bad.status_code == 401
    missing = await client.post(
        "/api/v1/auth/login", data={"username": "nobody", "password": PASSWORD}
    )
    assert missing.status_code == 401


async def test_refresh_rotates_token(client):
    await client.post(REGISTER, json=VALID)
    tokens = await login(client, "ivan")

    response = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 200
    assert response.json()["refresh_token"] != tokens["refresh_token"]

    # старый refresh больше не работает
    again = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert again.status_code == 401


async def test_refresh_rejects_access_token(client):
    await client.post(REGISTER, json=VALID)
    tokens = await login(client, "ivan")
    response = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]}
    )
    assert response.status_code == 401


async def test_logout(client):
    await client.post(REGISTER, json=VALID)
    tokens = await login(client, "ivan")
    body = {"refresh_token": tokens["refresh_token"]}

    assert (
        await client.post("/api/v1/auth/logout", json=body)
    ).status_code == 204
    assert (
        await client.post("/api/v1/auth/refresh", json=body)
    ).status_code == 401


async def test_change_password(client):
    await client.post(REGISTER, json=VALID)
    first = await login(client, "ivan")
    second = await login(client, "ivan")
    headers = {"Authorization": f"Bearer {first['access_token']}"}

    response = await client.post(
        "/api/v1/auth/change-password",
        json={"old_password": PASSWORD, "new_password": "newpass456"},
        headers=headers,
    )
    assert response.status_code == 204

    old = await client.post(
        "/api/v1/auth/login", data={"username": "ivan", "password": PASSWORD}
    )
    assert old.status_code == 401
    await login(client, "ivan", "newpass456")

    # все выданные ранее refresh-токены отозваны
    for tokens in (first, second):
        refreshed = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert refreshed.status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        {"old_password": "wrong123", "new_password": "newpass456"},
        {"old_password": PASSWORD, "new_password": PASSWORD},
        {"old_password": PASSWORD, "new_password": "weak"},
    ],
)
async def test_change_password_invalid(client, body):
    headers = await register_and_login(client, "ivan")
    response = await client.post(
        "/api/v1/auth/change-password", json=body, headers=headers
    )
    assert response.status_code == 422


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer garbage"}])
async def test_protected_endpoint_requires_token(client, headers):
    response = await client.get("/api/v1/users/me", headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
