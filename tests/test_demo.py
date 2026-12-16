"""Демоданные: создаются один раз, без будущих дат, доступны по API."""

import datetime as dt

from sqlalchemy import func, select

from app import demo
from app.db.session import session_maker
from app.models import Group, Notification, RegularPayment, Transaction, User
from tests.conftest import login

TODAY = dt.date(2026, 12, 16)


async def seed(today: dt.date = TODAY) -> bool:
    async with session_maker() as session:
        return await demo.seed_demo(session, today)


async def count(model) -> int:
    async with session_maker() as session:
        return await session.scalar(select(func.count()).select_from(model))


async def test_seed_creates_data_once():
    assert await seed() is True
    transactions = await count(Transaction)
    assert await count(User) == 2
    assert await count(Group) == 1
    assert await count(RegularPayment) == 4
    assert transactions > 100

    assert await seed() is False
    assert await count(Transaction) == transactions
    assert await count(Notification) == 0


async def test_no_future_transactions_and_six_months():
    await seed()
    async with session_maker() as session:
        first, last = (
            await session.execute(
                select(func.min(Transaction.date), func.max(Transaction.date))
            )
        ).one()
        next_payment = await session.scalar(
            select(func.min(RegularPayment.next_date))
        )
    assert last <= TODAY
    assert first == dt.date(2026, 7, 1)
    # ближайший платёж завтра, чтобы воркер сразу прислал напоминание
    assert next_payment == TODAY + dt.timedelta(days=1)


async def test_short_month_uses_last_day():
    assert demo.on_day(dt.date(2026, 2, 1), 30) == dt.date(2026, 2, 28)
    await seed(dt.date(2026, 3, 31))
    async with session_maker() as session:
        days = await session.scalars(
            select(Transaction.date).where(
                Transaction.date.between(
                    dt.date(2026, 2, 1), dt.date(2026, 2, 28)
                )
            )
        )
        assert max(days) == dt.date(2026, 2, 28)


async def test_demo_user_sees_analytics_and_group(client):
    await seed()
    tokens = await login(client, "anna", demo.DEMO_PASSWORD)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    period = {"date_from": "2026-12-01", "date_to": "2026-12-31"}

    summary = (
        await client.get(
            "/api/v1/analytics/summary", params=period, headers=headers
        )
    ).json()
    assert float(summary["income"]) > 0
    assert float(summary["expense"]) > 0

    groups = (await client.get("/api/v1/groups", headers=headers)).json()
    assert [g["name"] for g in groups] == ["Семья"]
    assert {m["login"] for m in groups[0]["members"]} == {"anna", "boris"}

    shared = await client.get(
        "/api/v1/transactions",
        params={"group_id": groups[0]["id"]},
        headers=headers,
    )
    assert shared.json()["total"] > 0

    advice = (
        await client.get("/api/v1/analytics/recommendations", headers=headers)
    ).json()
    assert advice["recommendations"]


async def test_main_uses_today():
    await demo.main()
    async with session_maker() as session:
        last = await session.scalar(select(func.max(Transaction.date)))
    assert last <= dt.date.today()
    assert await count(User) == 2
