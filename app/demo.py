"""Демоданные для первого запуска.

Два пользователя, семейная группа, полгода транзакций и регулярные
платежи: сразу есть что посмотреть в аналитике, графиках и
рекомендациях. В Docker Compose скрипт запускается перед стартом API,
если DEMO_DATA=true. Повторный запуск ничего не меняет: если
пользователь anna уже есть, данные не добавляются.

Запуск вручную: python -m app.demo
"""

import asyncio
import calendar
import datetime as dt
import logging
import random
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.session import session_maker
from app.models import (
    Category,
    CategoryKind,
    Group,
    GroupMember,
    GroupRole,
    PaymentPeriod,
    RegularPayment,
    Transaction,
    User,
)

logger = logging.getLogger("app.demo")

DEMO_PASSWORD = "demo12345"
MONTHS = 6  # текущий месяц и пять предыдущих

EXPENSE = CategoryKind.EXPENSE
INCOME = CategoryKind.INCOME


class DemoBuilder:
    """Транзакции за несколько месяцев без дат в будущем."""

    def __init__(self, session: AsyncSession, today: dt.date) -> None:
        self.session = session
        self.today = today
        # фиксированное зерно: у всех одинаковые демоданные
        self.rng = random.Random(2026)

    def amount(self, low: int, high: int) -> Decimal:
        """Случайная сумма в рублях с копейками."""
        return Decimal(self.rng.randrange(low * 100, high * 100)) / 100

    def add(
        self,
        user: User,
        category: Category,
        title: str,
        amount: Decimal | int,
        day: dt.date,
        group: Group | None = None,
    ) -> None:
        """Добавляет транзакцию, если её дата уже наступила."""
        if day > self.today:
            return
        self.session.add(
            Transaction(
                user_id=user.id,
                category=category,
                group_id=group.id if group else None,
                title=title,
                amount=Decimal(amount),
                date=day,
            )
        )

    def months(self) -> list[dt.date]:
        """Первые числа месяцев от самого старого к текущему."""
        current = self.today.replace(day=1)
        return [
            current - relativedelta(months=n)
            for n in range(MONTHS - 1, -1, -1)
        ]


def on_day(month: dt.date, day: int) -> dt.date:
    """Число месяца; для коротких месяцев — последний день."""
    return month.replace(
        day=min(day, calendar.monthrange(month.year, month.month)[1])
    )


async def _system_categories(session: AsyncSession) -> dict[str, Category]:
    rows = await session.scalars(
        select(Category).where(Category.user_id.is_(None))
    )
    return {c.name: c for c in rows}


async def seed_demo(session: AsyncSession, today: dt.date) -> bool:
    """Создаёт демоданные. Возвращает False, если они уже есть."""
    if await session.scalar(select(User.id).where(User.login == "anna")):
        return False

    password_hash = hash_password(DEMO_PASSWORD)
    anna = User(
        first_name="Анна",
        last_name="Смирнова",
        login="anna",
        password_hash=password_hash,
    )
    boris = User(
        first_name="Борис",
        last_name="Смирнов",
        login="boris",
        password_hash=password_hash,
    )
    session.add_all([anna, boris])
    await session.flush()

    family = Group(name="Семья")
    family.members = [
        GroupMember(user_id=anna.id, role=GroupRole.OWNER),
        GroupMember(user_id=boris.id, role=GroupRole.MEMBER),
    ]
    sport = Category(name="Спорт", kind=EXPENSE, user_id=anna.id)
    session.add_all([family, sport])
    await session.flush()

    cat = await _system_categories(session)
    b = DemoBuilder(session, today)
    months = b.months()
    for index, month in enumerate(months):
        is_current = index == len(months) - 1

        # Анна: доходы
        b.add(anna, cat["Зарплата"], "Зарплата", 95_000, on_day(month, 5))
        if index % 2 == 0:
            b.add(
                anna,
                cat["Подработка"],
                "Перевод за проект",
                b.amount(12_000, 18_000),
                on_day(month, 20),
            )
        b.add(
            anna,
            cat["Проценты и кешбэк"],
            "Кешбэк по карте",
            b.amount(300, 900),
            on_day(month, 28),
        )

        # Анна: личные расходы
        for day in (3, 10, 17, 24):
            b.add(
                anna,
                cat["Продукты"],
                "Продукты",
                b.amount(1_500, 3_500),
                on_day(month, day),
            )
        for day in (6, 13, 21, 27):
            b.add(
                anna,
                cat["Транспорт"],
                "Такси",
                b.amount(250, 900),
                on_day(month, day),
            )
        # в текущем месяце кафе заметно больше — это увидят рекомендации
        for day in (8, 15, 22) if not is_current else (2, 4, 7, 9, 11, 14):
            b.add(
                anna,
                cat["Кафе и рестораны"],
                "Кафе",
                b.amount(900, 2_800),
                on_day(month, day),
            )
        b.add(anna, cat["Подписки"], "Музыка", 299, on_day(month, 10))
        b.add(anna, cat["Подписки"], "Кино онлайн", 399, on_day(month, 10))
        b.add(
            anna,
            cat["Связь и интернет"],
            "Домашний интернет",
            650,
            on_day(month, 12),
        )
        b.add(anna, sport, "Абонемент в зал", 2_500, on_day(month, 1))
        b.add(
            anna,
            cat["Развлечения"],
            "Концерт",
            b.amount(1_500, 4_000),
            on_day(month, 18),
        )
        if index % 2 == 1:
            b.add(
                anna,
                cat["Одежда"],
                "Одежда",
                b.amount(3_000, 9_000),
                on_day(month, 16),
            )
        if index % 3 == 0:
            b.add(
                anna,
                cat["Здоровье"],
                "Аптека",
                b.amount(500, 2_000),
                on_day(month, 19),
            )

        # Борис: доходы и личные расходы
        b.add(boris, cat["Зарплата"], "Зарплата", 80_000, on_day(month, 10))
        b.add(boris, cat["Транспорт"], "Проездной", 2_900, on_day(month, 1))
        b.add(
            boris,
            cat["Связь и интернет"],
            "Мобильная связь",
            450,
            on_day(month, 7),
        )
        b.add(
            boris,
            cat["Развлечения"],
            "Игры",
            b.amount(500, 2_500),
            on_day(month, 23),
        )

        # общие расходы семьи
        b.add(
            anna,
            cat["Жильё и ЖКХ"],
            "Аренда квартиры",
            35_000,
            on_day(month, 1),
            family,
        )
        b.add(
            boris,
            cat["Жильё и ЖКХ"],
            "Коммунальные услуги",
            b.amount(4_500, 7_500),
            on_day(month, 15),
            family,
        )
        for day in (5, 12, 19, 26):
            b.add(
                boris,
                cat["Продукты"],
                "Продукты на неделю",
                b.amount(3_000, 6_000),
                on_day(month, day),
                family,
            )

    # Платёж «Музыка» завтра: воркер сразу пришлёт напоминание
    tomorrow = today + dt.timedelta(days=1)
    next_month = today.replace(day=1) + relativedelta(months=1)
    session.add_all(
        [
            RegularPayment(
                user_id=anna.id,
                category_id=cat["Подписки"].id,
                title="Музыка",
                amount=Decimal(299),
                period=PaymentPeriod.MONTHLY,
                next_date=tomorrow,
            ),
            RegularPayment(
                user_id=anna.id,
                category_id=cat["Жильё и ЖКХ"].id,
                title="Аренда квартиры",
                amount=Decimal(35_000),
                period=PaymentPeriod.MONTHLY,
                next_date=next_month,
            ),
            RegularPayment(
                user_id=anna.id,
                category_id=sport.id,
                title="Тренер",
                amount=Decimal(1_500),
                period=PaymentPeriod.WEEKLY,
                next_date=today + dt.timedelta(days=4),
            ),
            RegularPayment(
                user_id=boris.id,
                category_id=cat["Связь и интернет"].id,
                title="Мобильная связь",
                amount=Decimal(450),
                period=PaymentPeriod.MONTHLY,
                next_date=on_day(next_month, 7),
            ),
        ]
    )
    await session.commit()
    return True


async def main() -> None:
    """Заполняет базу демоданными, если их ещё нет."""
    async with session_maker() as session:
        created = await seed_demo(session, dt.date.today())
    logger.info(
        "Demo data created" if created else "Demo data already exists, skipped"
    )


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    asyncio.run(main())
