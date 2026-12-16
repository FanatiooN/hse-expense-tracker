"""Фоновый воркер напоминаний о регулярных платежах.

Раз в несколько секунд забирает из Redis наступившие таймеры, создаёт
уведомление, публикует его в канал пользователя и переставляет таймер
на следующий период. Запуск: python -m app.worker
"""

import asyncio
import datetime as dt
import logging

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.core.redis import create_redis
from app.db.session import session_maker
from app.models import RegularPayment
from app.services.notifications import create_reminder_notification, publish
from app.services.reminders import REMINDERS_KEY, next_occurrence, schedule

logger = logging.getLogger("app.worker")


async def process_due_reminders(
    redis: Redis, sessions: async_sessionmaker, now: dt.datetime
) -> int:
    """Отправляет наступившие напоминания, возвращает их число."""
    hour = get_settings().reminder_hour_utc
    due = await redis.zrangebyscore(REMINDERS_KEY, "-inf", now.timestamp())
    sent = 0
    for member in due:
        # ZREM атомарен: если элемент уже снял другой воркер, вернётся 0
        if not await redis.zrem(REMINDERS_KEY, member):
            continue
        async with sessions() as session:
            payment = await session.get(RegularPayment, int(member))
            if payment is None or not payment.is_active:
                continue
            note = await create_reminder_notification(session, payment)
            next_date = next_occurrence(payment.next_date, payment.period)
            # пропущенные за время простоя периоды не догоняем
            while next_date < now.date():
                next_date = next_occurrence(next_date, payment.period)
            payment.next_date = next_date
            await session.commit()
            await schedule(redis, payment, hour)
            await publish(redis, note)
            sent += 1
    return sent


async def rebuild_schedule(redis: Redis, sessions: async_sessionmaker) -> int:
    """Восстанавливает таймеры всех активных платежей.

    Нужно, например, после потери данных Redis.
    """
    hour = get_settings().reminder_hour_utc
    async with sessions() as session:
        payments = list(
            await session.scalars(
                select(RegularPayment).where(RegularPayment.is_active)
            )
        )
    for payment in payments:
        await schedule(redis, payment, hour)
    return len(payments)


async def run_worker() -> None:
    settings = get_settings()
    redis = create_redis(settings.redis_url)
    logger.info(
        "Rebuilt %d reminders", await rebuild_schedule(redis, session_maker)
    )
    try:
        while True:
            try:
                sent = await process_due_reminders(
                    redis, session_maker, dt.datetime.now(dt.UTC)
                )
                if sent:
                    logger.info("Sent %d reminders", sent)
            except Exception:
                # сбой БД или Redis не должен останавливать воркер
                logger.exception("Failed to process reminders")
            await asyncio.sleep(settings.reminder_poll_seconds)
    finally:
        await redis.aclose()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    asyncio.run(run_worker())
