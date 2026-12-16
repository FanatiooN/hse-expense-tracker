import datetime as dt
import json

import pytest
from sqlalchemy import select

from app import worker
from app.db.session import session_maker
from app.models import Notification, RegularPayment
from app.services.reminders import REMINDERS_KEY, remind_at
from app.worker import process_due_reminders, rebuild_schedule
from tests.conftest import category_id

TOMORROW = dt.date.today() + dt.timedelta(days=1)
FIRES_AT = remind_at(TOMORROW, 9) + dt.timedelta(seconds=1)


async def create_payment(
    client, headers, next_date=TOMORROW, period="monthly"
) -> dict:
    body = {
        "title": "Интернет",
        "amount": "600",
        "category_id": await category_id(client, headers, "Связь и интернет"),
        "period": period,
        "next_date": next_date.isoformat(),
    }
    response = await client.post(
        "/api/v1/regular-payments", json=body, headers=headers
    )
    assert response.status_code == 201
    return response.json()


async def notifications() -> list[Notification]:
    async with session_maker() as session:
        return list(
            await session.scalars(
                select(Notification).order_by(Notification.id)
            )
        )


async def test_due_reminder_creates_notification(client, user_headers, redis):
    payment = await create_payment(client, user_headers)

    assert await process_due_reminders(redis, session_maker, FIRES_AT) == 1

    [note] = await notifications()
    assert (
        note.message
        == f"Скоро платёж «Интернет» ({TOMORROW:%d.%m.%Y}) — 600.00"
    )
    assert note.regular_payment_id == payment["id"]
    assert note.is_read is False

    async with session_maker() as session:
        stored = await session.get(RegularPayment, payment["id"])
    next_month = dt.date.fromisoformat(
        (
            await client.get(
                f"/api/v1/regular-payments/{payment['id']}",
                headers=user_headers,
            )
        ).json()["next_date"]
    )
    assert stored.next_date == next_month > TOMORROW
    score = await redis.zscore(REMINDERS_KEY, str(payment["id"]))
    assert score == remind_at(next_month, 9).timestamp()

    # повторный вызов с тем же временем ничего не отправляет
    assert await process_due_reminders(redis, session_maker, FIRES_AT) == 0


async def test_not_due_yet(client, user_headers, redis):
    await create_payment(client, user_headers)
    early = FIRES_AT - dt.timedelta(hours=1)
    assert await process_due_reminders(redis, session_maker, early) == 0
    assert await notifications() == []


async def test_weekly_payment_moves_by_week(client, user_headers, redis):
    payment = await create_payment(client, user_headers, period="weekly")
    await process_due_reminders(redis, session_maker, FIRES_AT)
    async with session_maker() as session:
        stored = await session.get(RegularPayment, payment["id"])
    assert stored.next_date == TOMORROW + dt.timedelta(days=7)


async def test_missed_periods_are_skipped(client, user_headers, redis):
    payment = await create_payment(client, user_headers, period="weekly")
    late = FIRES_AT + dt.timedelta(days=20)
    assert await process_due_reminders(redis, session_maker, late) == 1
    async with session_maker() as session:
        stored = await session.get(RegularPayment, payment["id"])
    assert stored.next_date == TOMORROW + dt.timedelta(days=21)


async def test_notification_is_published(client, user_headers, redis):
    payment = await create_payment(client, user_headers)
    me = (await client.get("/api/v1/users/me", headers=user_headers)).json()
    pubsub = redis.pubsub()
    await pubsub.subscribe(f"notifications:{me['id']}")
    await pubsub.get_message(timeout=1)  # подтверждение подписки

    await process_due_reminders(redis, session_maker, FIRES_AT)

    message = await pubsub.get_message(
        ignore_subscribe_messages=True, timeout=2
    )
    await pubsub.aclose()
    payload = json.loads(message["data"])
    assert payload["regular_payment_id"] == payment["id"]
    assert payload["message"].startswith("Скоро платёж «Интернет»")
    assert set(payload) == {
        "id",
        "message",
        "regular_payment_id",
        "created_at",
    }


async def test_deleted_payment_is_dropped(redis):
    await redis.zadd(REMINDERS_KEY, {"999999": 0})
    assert await process_due_reminders(redis, session_maker, FIRES_AT) == 0
    assert await redis.zcard(REMINDERS_KEY) == 0


async def test_inactive_payment_is_dropped(client, user_headers, redis):
    payment = await create_payment(client, user_headers)
    async with session_maker() as session:
        stored = await session.get(RegularPayment, payment["id"])
        stored.is_active = False
        await session.commit()
    assert await process_due_reminders(redis, session_maker, FIRES_AT) == 0
    assert await redis.zcard(REMINDERS_KEY) == 0
    assert await notifications() == []


async def test_rebuild_schedule(client, user_headers, redis):
    first = await create_payment(client, user_headers)
    second = await create_payment(
        client, user_headers, next_date=TOMORROW + dt.timedelta(5)
    )
    paused = await create_payment(client, user_headers)
    await client.patch(
        f"/api/v1/regular-payments/{paused['id']}",
        json={"is_active": False},
        headers=user_headers,
    )
    await redis.flushdb()

    assert await rebuild_schedule(redis, session_maker) == 2
    members = await redis.zrange(REMINDERS_KEY, 0, -1)
    assert members == [str(first["id"]), str(second["id"])]


class StopLoopError(Exception):
    pass


async def _stop(_seconds):
    raise StopLoopError


async def test_run_worker_loop(client, user_headers, redis, monkeypatch):
    payment = await create_payment(
        client, user_headers, next_date=dt.date.today()
    )
    await redis.flushdb()
    monkeypatch.setattr(worker.asyncio, "sleep", _stop)

    with pytest.raises(StopLoopError):
        await worker.run_worker()

    # таймер восстановлен и сработал: напоминание о платеже сегодня
    [note] = await notifications()
    assert note.regular_payment_id == payment["id"]


async def test_run_worker_survives_errors(monkeypatch, caplog):
    async def broken(*args):
        raise RuntimeError("db is down")

    monkeypatch.setattr(worker, "process_due_reminders", broken)
    monkeypatch.setattr(worker.asyncio, "sleep", _stop)
    with pytest.raises(StopLoopError):
        await worker.run_worker()
    assert "Failed to process reminders" in caplog.text
