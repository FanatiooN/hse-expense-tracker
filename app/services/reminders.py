"""Таймеры напоминаний о регулярных платежах.

Расписание хранится в Redis в отсортированном множестве: элемент — id платежа,
score — Unix-время, когда нужно отправить напоминание. Воркер забирает
элементы, у которых время уже наступило.
"""

import datetime as dt

from dateutil.relativedelta import relativedelta
from redis.asyncio import Redis

from app.models import PaymentPeriod, RegularPayment

REMINDERS_KEY = "reminders"


def next_occurrence(day: dt.date, period: PaymentPeriod) -> dt.date:
    """Дата следующего платежа.

    Для ежемесячных платежей relativedelta не выходит за конец месяца:
    31.01 → 28.02. Следующий сдвиг считается уже от 28.02, поэтому получится
    28.03, а не 31.03 — осознанное упрощение.
    """
    if period == PaymentPeriod.WEEKLY:
        return day + dt.timedelta(days=7)
    return day + relativedelta(months=1)


def remind_at(next_date: dt.date, hour: int) -> dt.datetime:
    """Время напоминания: заданный час (UTC) накануне дня платежа."""
    day_before = next_date - dt.timedelta(days=1)
    return dt.datetime.combine(day_before, dt.time(hour), tzinfo=dt.UTC)


async def schedule(redis: Redis, payment: RegularPayment, hour: int) -> None:
    """Ставит или переставляет таймер; для неактивного платежа снимает его."""
    if not payment.is_active:
        await unschedule(redis, payment.id)
        return
    score = remind_at(payment.next_date, hour).timestamp()
    await redis.zadd(REMINDERS_KEY, {str(payment.id): score})


async def unschedule(redis: Redis, payment_id: int) -> None:
    await redis.zrem(REMINDERS_KEY, str(payment_id))
