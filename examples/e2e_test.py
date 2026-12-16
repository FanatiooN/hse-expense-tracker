"""Сквозной тест против запущенного стека (app + worker + db + redis).

Запуск: docker compose --profile test run --rm e2e
Стек между запусками не очищается, поэтому логины уникальные.
"""

import asyncio
import csv
import datetime as dt
import io
import json
import os
from uuid import uuid4

import httpx
import pytest
import websockets

BASE_URL = os.environ.get("E2E_BASE_URL", "http://localhost:8000")
API = f"{BASE_URL}/api/v1"
WS_URL = BASE_URL.replace("http", "ws", 1) + "/api/v1/ws/notifications"
PASSWORD = "secret123"


@pytest.fixture
async def http():
    async with httpx.AsyncClient(base_url=API, timeout=10) as client:
        yield client


async def register(http: httpx.AsyncClient, name: str) -> tuple[str, dict]:
    """Регистрирует пользователя; возвращает логин и пару токенов."""
    login = f"{name}_{uuid4().hex[:8]}"
    response = await http.post(
        "/auth/register",
        json={
            "first_name": name,
            "last_name": "E2E",
            "login": login,
            "password": PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    tokens = await http.post(
        "/auth/login", data={"username": login, "password": PASSWORD}
    )
    assert tokens.status_code == 200
    return login, tokens.json()


def auth(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


async def category(http: httpx.AsyncClient, headers: dict, name: str) -> int:
    items = (await http.get("/categories", headers=headers)).json()
    return next(c["id"] for c in items if c["name"] == name)


async def spend(http, headers, amount, name="Продукты", group_id=None) -> None:
    response = await http.post(
        "/transactions",
        json={
            "title": "Покупка",
            "amount": amount,
            "date": dt.date.today().isoformat(),
            "category_id": await category(http, headers, name),
            "group_id": group_id,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text


async def test_full_scenario(http):
    # 1. два пользователя
    alice_login, alice_tokens = await register(http, "alice")
    bob_login, bob_tokens = await register(http, "bob")
    alice, bob = auth(alice_tokens), auth(bob_tokens)

    # 2. семейная группа
    group = (
        await http.post("/groups", json={"name": "Семья"}, headers=alice)
    ).json()
    added = await http.post(
        f"/groups/{group['id']}/members",
        json={"login": bob_login},
        headers=alice,
    )
    assert added.status_code == 201, added.text

    # 3. личные и общие транзакции, аналитика
    await spend(http, alice, "50000", name="Зарплата")
    await spend(http, alice, "1000")
    await spend(http, alice, "300", group_id=group["id"])
    await spend(http, bob, "200", name="Транспорт", group_id=group["id"])

    summary = (await http.get("/analytics/summary", headers=alice)).json()
    assert (summary["income"], summary["expense"]) == ("50000.00", "1000.00")
    assert summary["savings_rate"] == 98.0

    shared = (
        await http.get(f"/groups/{group['id']}/analytics", headers=bob)
    ).json()
    assert shared["summary"]["expense"] == "500.00"
    assert {m["login"]: m["expense"] for m in shared["by_member"]} == {
        alice_login: "300.00",
        bob_login: "200.00",
    }

    advice = (
        await http.get("/analytics/recommendations", headers=alice)
    ).json()
    assert "good_savings" in [r["code"] for r in advice["recommendations"]]

    # 4. платёж на сегодня: таймер уже наступил, воркер пришлёт
    # напоминание при ближайшем опросе
    async with websockets.connect(
        f"{WS_URL}?token={alice_tokens['access_token']}"
    ) as ws:
        today = dt.date.today()
        payment = await http.post(
            "/regular-payments",
            json={
                "title": "Интернет",
                "amount": "600",
                "category_id": await category(http, alice, "Связь и интернет"),
                "period": "monthly",
                "next_date": today.isoformat(),
            },
            headers=alice,
        )
        assert payment.status_code == 201, payment.text
        note = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))

    assert (
        note["message"]
        == f"Скоро платёж «Интернет» ({today:%d.%m.%Y}) — 600.00"
    )
    assert note["regular_payment_id"] == payment.json()["id"]
    unread = (
        await http.get(
            "/notifications", params={"is_read": False}, headers=alice
        )
    ).json()
    assert note["id"] in [n["id"] for n in unread["items"]]

    # 5. экспорт CSV
    exported = await http.get(
        "/transactions/export", params={"format": "csv"}, headers=alice
    )
    assert exported.status_code == 200
    rows = list(csv.reader(io.StringIO(exported.content.decode("utf-8-sig"))))
    assert rows[0] == ["date", "title", "kind", "category", "amount"]
    assert len(rows) == 3  # только личные транзакции alice

    # 6. обновление токена, смена пароля, отзыв старых refresh-токенов
    refreshed = await http.post(
        "/auth/refresh", json={"refresh_token": alice_tokens["refresh_token"]}
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    reused = await http.post(
        "/auth/refresh", json={"refresh_token": alice_tokens["refresh_token"]}
    )
    assert reused.status_code == 401

    changed = await http.post(
        "/auth/change-password",
        json={"old_password": PASSWORD, "new_password": "newsecret456"},
        headers=auth(new_tokens),
    )
    assert changed.status_code == 204
    new_refresh = {"refresh_token": new_tokens["refresh_token"]}
    revoked = await http.post("/auth/refresh", json=new_refresh)
    assert revoked.status_code == 401
    relogin = await http.post(
        "/auth/login",
        data={"username": alice_login, "password": "newsecret456"},
    )
    assert relogin.status_code == 200
