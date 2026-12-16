import datetime as dt

import pytest

from app.services.reminders import REMINDERS_KEY, remind_at
from tests.conftest import add_transaction, category_id

URL = "/api/v1/regular-payments"


def in_days(n: int) -> str:
    return (dt.date.today() + dt.timedelta(days=n)).isoformat()


def score_for(day: str) -> float:
    return remind_at(dt.date.fromisoformat(day), 9).timestamp()


async def payment_body(client, headers, **kw) -> dict:
    body = {
        "title": "Интернет",
        "amount": "600",
        "category_id": await category_id(client, headers, "Связь и интернет"),
        "period": "monthly",
        "next_date": in_days(10),
    }
    return body | kw


async def create(client, headers, **kw) -> dict:
    response = await client.post(
        URL, json=await payment_body(client, headers, **kw), headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_schedules_reminder(client, user_headers, redis):
    payment = await create(client, user_headers)
    assert payment["amount"] == "600.00"
    assert payment["is_active"] is True
    assert payment["category"]["name"] == "Связь и интернет"
    assert await redis.zscore(REMINDERS_KEY, str(payment["id"])) == score_for(
        in_days(10)
    )


async def test_today_is_allowed(client, user_headers):
    await create(client, user_headers, next_date=in_days(0))


@pytest.mark.parametrize(
    "patch",
    [
        {"next_date": in_days(-1)},
        {"period": "daily"},
        {"amount": "0"},
        {"title": ""},
    ],
)
async def test_create_validation(client, user_headers, patch):
    body = await payment_body(client, user_headers, **patch)
    assert (
        await client.post(URL, json=body, headers=user_headers)
    ).status_code == 422


async def test_income_category_rejected(client, user_headers):
    salary = await category_id(client, user_headers, "Зарплата")
    body = await payment_body(client, user_headers, category_id=salary)
    response = await client.post(URL, json=body, headers=user_headers)
    assert response.status_code == 422
    assert (
        response.json()["detail"]
        == "Regular payment must use an expense category"
    )


async def test_foreign_category(client, user_headers, other_headers):
    own = await client.post(
        "/api/v1/categories",
        json={"name": "Хобби", "kind": "expense"},
        headers=user_headers,
    )
    body = await payment_body(
        client, other_headers, category_id=own.json()["id"]
    )
    assert (
        await client.post(URL, json=body, headers=other_headers)
    ).status_code == 404


async def test_list_and_get(client, user_headers, other_headers):
    late = await create(client, user_headers, next_date=in_days(20))
    soon = await create(client, user_headers, next_date=in_days(5))
    await create(client, other_headers)

    data = (await client.get(URL, headers=user_headers)).json()
    assert data["total"] == 2
    assert [p["id"] for p in data["items"]] == [soon["id"], late["id"]]
    page = (
        await client.get(
            URL, params={"size": 1, "page": 2}, headers=user_headers
        )
    ).json()
    assert [p["id"] for p in page["items"]] == [late["id"]]

    assert (
        await client.get(f"{URL}/{soon['id']}", headers=user_headers)
    ).status_code == 200
    assert (
        await client.get(f"{URL}/{soon['id']}", headers=other_headers)
    ).status_code == 404


async def test_update_reschedules(client, user_headers, redis):
    payment = await create(client, user_headers)
    url, member = f"{URL}/{payment['id']}", str(payment["id"])

    response = await client.patch(
        url, json={"next_date": in_days(3)}, headers=user_headers
    )
    assert response.status_code == 200
    assert await redis.zscore(REMINDERS_KEY, member) == score_for(in_days(3))

    await client.patch(url, json={"is_active": False}, headers=user_headers)
    assert await redis.zscore(REMINDERS_KEY, member) is None

    body = (
        await client.patch(url, json={"is_active": True}, headers=user_headers)
    ).json()
    assert body["is_active"] is True
    assert await redis.zscore(REMINDERS_KEY, member) == score_for(in_days(3))


@pytest.mark.parametrize(
    "body",
    [{}, {"next_date": in_days(-1)}, {"amount": "-5"}, {"period": "yearly"}],
)
async def test_update_validation(client, user_headers, body):
    payment = await create(client, user_headers)
    response = await client.patch(
        f"{URL}/{payment['id']}", json=body, headers=user_headers
    )
    assert response.status_code == 422


async def test_update_category(client, user_headers):
    payment = await create(client, user_headers)
    url = f"{URL}/{payment['id']}"
    subs = await category_id(client, user_headers, "Подписки")
    salary = await category_id(client, user_headers, "Зарплата")
    body = (
        await client.patch(
            url, json={"category_id": subs}, headers=user_headers
        )
    ).json()
    assert body["category"]["name"] == "Подписки"
    response = await client.patch(
        url, json={"category_id": salary}, headers=user_headers
    )
    assert response.status_code == 422


async def test_update_foreign(client, user_headers, other_headers):
    payment = await create(client, user_headers)
    response = await client.patch(
        f"{URL}/{payment['id']}", json={"title": "x"}, headers=other_headers
    )
    assert response.status_code == 404


async def test_delete(client, user_headers, other_headers, redis):
    payment = await create(client, user_headers)
    url = f"{URL}/{payment['id']}"
    assert (await client.delete(url, headers=other_headers)).status_code == 404
    assert (await client.delete(url, headers=user_headers)).status_code == 204
    assert await redis.zscore(REMINDERS_KEY, str(payment["id"])) is None
    assert (await client.get(url, headers=user_headers)).status_code == 404


async def test_category_used_by_payment_cannot_be_deleted(
    client, user_headers
):
    own = await client.post(
        "/api/v1/categories",
        json={"name": "Хобби", "kind": "expense"},
        headers=user_headers,
    )
    await create(client, user_headers, category_id=own.json()["id"])
    response = await client.delete(
        f"/api/v1/categories/{own.json()['id']}", headers=user_headers
    )
    assert response.status_code == 409


async def test_regular_payments_in_recommendations(client, user_headers):
    today = dt.date.today().isoformat()
    await add_transaction(
        client, user_headers, amount="1000", day=today, category="Зарплата"
    )
    await add_transaction(client, user_headers, amount="10", day=today)
    # 100 в неделю ≈ 433 в месяц — больше 25% дохода
    await create(client, user_headers, amount="100", period="weekly")
    body = (
        await client.get(
            "/api/v1/analytics/recommendations", headers=user_headers
        )
    ).json()
    assert "regular_payments_high" in [
        r["code"] for r in body["recommendations"]
    ]
