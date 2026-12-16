import datetime as dt

import pytest

from tests.conftest import add_transaction, create_shared_group

URL = "/api/v1/analytics"
MARCH = {"date_from": "2026-03-01", "date_to": "2026-03-31"}


@pytest.fixture
async def march(client, user_headers):
    """Март 2026: доход 100000, Продукты 30000, Транспорт 20000."""
    h = user_headers
    await add_transaction(
        client, h, amount="100000", day="2026-03-05", category="Зарплата"
    )
    await add_transaction(client, h, amount="10000", day="2026-03-06")
    await add_transaction(client, h, amount="20000", day="2026-03-20")
    await add_transaction(
        client, h, amount="20000", day="2026-03-25", category="Транспорт"
    )
    # апрель — вне периода
    await add_transaction(client, h, amount="777", day="2026-04-01")


async def test_summary(client, user_headers, march):
    response = await client.get(
        f"{URL}/summary", params=MARCH, headers=user_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["income"] == "100000.00"
    assert body["expense"] == "50000.00"
    assert body["balance"] == "50000.00"
    assert body["savings_rate"] == 50.0


async def test_summary_without_income(client, user_headers):
    await add_transaction(client, user_headers, amount="10", day="2026-03-01")
    body = (
        await client.get(f"{URL}/summary", params=MARCH, headers=user_headers)
    ).json()
    assert body["savings_rate"] is None
    assert body["balance"] == "-10.00"


async def test_summary_empty_period(client, user_headers):
    body = (
        await client.get(f"{URL}/summary", params=MARCH, headers=user_headers)
    ).json()
    assert (body["income"], body["expense"], body["balance"]) == (
        "0.00",
        "0.00",
        "0.00",
    )


async def test_summary_defaults_to_current_month(client, user_headers):
    today = dt.date.today()
    await add_transaction(
        client, user_headers, amount="5", day=today.isoformat()
    )
    body = (await client.get(f"{URL}/summary", headers=user_headers)).json()
    assert body["date_from"] == today.replace(day=1).isoformat()
    assert body["expense"] == "5.00"


async def test_bad_period(client, user_headers):
    params = {"date_from": "2026-03-31", "date_to": "2026-03-01"}
    for path in ("summary", "by-category", "by-period"):
        response = await client.get(
            f"{URL}/{path}", params=params, headers=user_headers
        )
        assert response.status_code == 422


async def test_group_transactions_excluded_from_personal(
    client, user_headers, other_headers
):
    gid = await create_shared_group(client, user_headers, "bob")
    await add_transaction(
        client, user_headers, amount="999", day="2026-03-01", group_id=gid
    )
    body = (
        await client.get(f"{URL}/summary", params=MARCH, headers=user_headers)
    ).json()
    assert body["expense"] == "0.00"


async def test_by_category(client, user_headers, march):
    response = await client.get(
        f"{URL}/by-category", params=MARCH, headers=user_headers
    )
    body = response.json()
    assert body["kind"] == "expense"
    assert body["total"] == "50000.00"
    assert [(i["name"], i["total"], i["share"]) for i in body["items"]] == [
        ("Продукты", "30000.00", 60.0),
        ("Транспорт", "20000.00", 40.0),
    ]

    income = await client.get(
        f"{URL}/by-category",
        params=MARCH | {"kind": "income"},
        headers=user_headers,
    )
    assert [(i["name"], i["share"]) for i in income.json()["items"]] == [
        ("Зарплата", 100.0)
    ]


async def test_by_period_month(client, user_headers, march):
    params = {
        "date_from": "2026-03-01",
        "date_to": "2026-04-30",
        "period": "month",
    }
    body = (
        await client.get(
            f"{URL}/by-period", params=params, headers=user_headers
        )
    ).json()
    assert body["period"] == "month"
    assert [
        (p["period_start"], p["income"], p["expense"]) for p in body["items"]
    ] == [
        ("2026-03-01", "100000.00", "50000.00"),
        ("2026-04-01", "0.00", "777.00"),
    ]


async def test_by_period_week_starts_on_monday(client, user_headers):
    # 2026-03-11 — среда, неделя начинается 2026-03-09
    await add_transaction(client, user_headers, amount="1", day="2026-03-11")
    await add_transaction(client, user_headers, amount="2", day="2026-03-15")
    params = MARCH | {"period": "week"}
    body = (
        await client.get(
            f"{URL}/by-period", params=params, headers=user_headers
        )
    ).json()
    assert [p["period_start"] for p in body["items"]] == ["2026-03-09"]


async def test_by_period_day(client, user_headers, march):
    params = MARCH | {"period": "day"}
    body = (
        await client.get(
            f"{URL}/by-period", params=params, headers=user_headers
        )
    ).json()
    assert len(body["items"]) == 4


async def test_by_period_bad_step(client, user_headers):
    params = {"period": "year"}
    response = await client.get(
        f"{URL}/by-period", params=params, headers=user_headers
    )
    assert response.status_code == 422


async def test_group_analytics(client, user_headers, other_headers):
    gid = await create_shared_group(client, user_headers, "bob")
    h, o = user_headers, other_headers
    await add_transaction(
        client, h, amount="300", day="2026-03-02", group_id=gid
    )
    await add_transaction(
        client, o, amount="100", day="2026-03-03", group_id=gid
    )
    await add_transaction(
        client,
        o,
        amount="50",
        day="2026-03-04",
        category="Транспорт",
        group_id=gid,
    )
    # личная трата bob не попадает в групповую аналитику
    await add_transaction(client, o, amount="1000", day="2026-03-04")

    response = await client.get(
        f"/api/v1/groups/{gid}/analytics", params=MARCH, headers=o
    )
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["expense"] == "450.00"
    members = {m["login"]: m["expense"] for m in body["by_member"]}
    assert members == {"alice": "300.00", "bob": "150.00"}
    assert [c["name"] for c in body["by_category"]] == [
        "Продукты",
        "Транспорт",
    ]
    assert len(body["by_month"]) == 1


async def test_group_analytics_access(client, user_headers, other_headers):
    group = (
        await client.post(
            "/api/v1/groups", json={"name": "A"}, headers=user_headers
        )
    ).json()
    url = f"/api/v1/groups/{group['id']}/analytics"
    assert (await client.get(url, headers=other_headers)).status_code == 404
    assert (await client.get(url)).status_code == 401
