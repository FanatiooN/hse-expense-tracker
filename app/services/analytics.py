"""Аналитика доходов и расходов: личная и по группам."""

import datetime as dt
from decimal import Decimal
from typing import Literal

from sqlalchemy import Date, case, cast, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, CategoryKind, Transaction, User
from app.schemas.analytics import (
    ByCategory,
    ByPeriod,
    CategoryShare,
    GroupAnalytics,
    MemberTotal,
    PeriodPoint,
    Summary,
)
from app.services.groups import get_group_for_member

Period = Literal["day", "week", "month"]

ZERO = Decimal("0.00")
CENT = Decimal("0.01")

_income = func.coalesce(
    func.sum(case((Category.kind == CategoryKind.INCOME, Transaction.amount))),
    0,
)
_expense = func.coalesce(
    func.sum(
        case((Category.kind == CategoryKind.EXPENSE, Transaction.amount))
    ),
    0,
)


def month_bounds(day: dt.date) -> tuple[dt.date, dt.date]:
    """Первый и последний день месяца, в который попадает day."""
    first = day.replace(day=1)
    next_month = (first + dt.timedelta(days=32)).replace(day=1)
    return first, next_month - dt.timedelta(days=1)


def resolve_period(
    date_from: dt.date | None,
    date_to: dt.date | None,
    today: dt.date | None = None,
) -> tuple[dt.date, dt.date]:
    """Подставляет границы текущего месяца вместо незаданных."""
    first, last = month_bounds(today or dt.date.today())
    return date_from or first, date_to or last


def _scope(user: User, group_id: int | None):
    """Личные транзакции пользователя или общие транзакции группы."""
    if group_id is None:
        return (Transaction.user_id == user.id, Transaction.group_id.is_(None))
    return (Transaction.group_id == group_id,)


def _period_filter(date_from: dt.date, date_to: dt.date):
    return (Transaction.date >= date_from, Transaction.date <= date_to)


def _base(*columns):
    return select(*columns).select_from(Transaction).join(Transaction.category)


def _money(value) -> Decimal:
    """SUM/COALESCE дают 0 без копеек — приводим к двум знакам."""
    return Decimal(value).quantize(CENT)


def _share(part: Decimal, total: Decimal) -> float:
    return round(float(part / total * 100), 1) if total else 0.0


async def summary(
    session: AsyncSession,
    user: User,
    date_from: dt.date,
    date_to: dt.date,
    group_id: int | None = None,
) -> Summary:
    query = _base(_income, _expense).where(
        *_scope(user, group_id), *_period_filter(date_from, date_to)
    )
    income, expense = (await session.execute(query)).one()
    income, expense = _money(income), _money(expense)
    savings = (
        round(float((income - expense) / income * 100), 1) if income else None
    )
    return Summary(
        date_from=date_from,
        date_to=date_to,
        income=income,
        expense=expense,
        balance=income - expense,
        savings_rate=savings,
    )


async def by_category(
    session: AsyncSession,
    user: User,
    kind: CategoryKind,
    date_from: dt.date,
    date_to: dt.date,
    group_id: int | None = None,
) -> ByCategory:
    total_col = func.sum(Transaction.amount)
    query = (
        _base(Category.id, Category.name, total_col)
        .where(*_scope(user, group_id), *_period_filter(date_from, date_to))
        .where(Category.kind == kind)
        .group_by(Category.id, Category.name)
        .order_by(total_col.desc(), Category.name)
    )
    rows = (await session.execute(query)).all()
    total = sum((r[2] for r in rows), ZERO)
    items = [
        CategoryShare(
            category_id=cid,
            name=name,
            total=amount,
            share=_share(amount, total),
        )
        for cid, name, amount in rows
    ]
    return ByCategory(kind=kind, total=total, items=items)


async def by_period(
    session: AsyncSession,
    user: User,
    period: Period,
    date_from: dt.date,
    date_to: dt.date,
    group_id: int | None = None,
) -> ByPeriod:
    # period проверен по Literal и подставляется литералом:
    # с bind-параметром PostgreSQL не сопоставит select и group by
    start = cast(
        func.date_trunc(literal_column(f"'{period}'"), Transaction.date), Date
    )
    query = (
        _base(start, _income, _expense)
        .where(*_scope(user, group_id), *_period_filter(date_from, date_to))
        .group_by(start)
        .order_by(start)
    )
    rows = (await session.execute(query)).all()
    items = [
        PeriodPoint(period_start=p, income=_money(i), expense=_money(e))
        for p, i, e in rows
    ]
    return ByPeriod(period=period, items=items)


async def group_analytics(
    session: AsyncSession,
    user: User,
    group_id: int,
    date_from: dt.date,
    date_to: dt.date,
) -> GroupAnalytics:
    """Сводка по записям группы: категории, участники, месяцы."""
    await get_group_for_member(session, user, group_id)
    members_query = (
        _base(User.id, User.login, _income, _expense)
        .join(User, User.id == Transaction.user_id)
        .where(*_scope(user, group_id), *_period_filter(date_from, date_to))
        .group_by(User.id, User.login)
        .order_by(User.login)
    )
    members = [
        MemberTotal(
            user_id=uid, login=login, income=_money(i), expense=_money(e)
        )
        for uid, login, i, e in (await session.execute(members_query)).all()
    ]
    categories = await by_category(
        session, user, CategoryKind.EXPENSE, date_from, date_to, group_id
    )
    months = await by_period(
        session, user, "month", date_from, date_to, group_id
    )
    return GroupAnalytics(
        group_id=group_id,
        summary=await summary(session, user, date_from, date_to, group_id),
        by_category=categories.items,
        by_member=members,
        by_month=months.items,
    )
