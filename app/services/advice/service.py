"""Рекомендации: агрегаты из БД, правила, текст от LLM."""

import asyncio
import datetime as dt
import hashlib
import json
import logging
import statistics
from decimal import Decimal

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import (
    Category,
    CategoryKind,
    PaymentPeriod,
    RegularPayment,
    Transaction,
    User,
)
from app.schemas.advice import AdviceResponse, RecommendationRead
from app.services import analytics
from app.services.advice.rules import FinanceSnapshot, Recommendation, evaluate
from app.services.llm.base import LLMClient, LLMError

logger = logging.getLogger(__name__)

LARGE_EXPENSE_FACTOR = 3
LARGE_EXPENSE_MIN_COUNT = 5
LOOKBACK_DAYS = 90


def _personal(user: User):
    return (Transaction.user_id == user.id, Transaction.group_id.is_(None))


async def _expenses_by_category(
    session: AsyncSession, user: User, start: dt.date, end: dt.date
) -> dict[str, Decimal]:
    query = (
        select(Category.name, func.sum(Transaction.amount))
        .select_from(Transaction)
        .join(Transaction.category)
        .where(*_personal(user), Category.kind == CategoryKind.EXPENSE)
        .where(Transaction.date >= start, Transaction.date <= end)
        .group_by(Category.name)
    )
    return {
        name: total for name, total in (await session.execute(query)).all()
    }


async def _large_expenses(
    session: AsyncSession, user: User, month_start: dt.date, today: dt.date
) -> list[Decimal]:
    """Траты месяца больше трёх медианных трат за 90 дней."""
    query = (
        select(Transaction.amount, Transaction.date)
        .join(Transaction.category)
        .where(*_personal(user), Category.kind == CategoryKind.EXPENSE)
        .where(Transaction.date > today - dt.timedelta(days=LOOKBACK_DAYS))
    )
    rows = (await session.execute(query)).all()
    if len(rows) < LARGE_EXPENSE_MIN_COUNT:
        return []
    median = statistics.median(amount for amount, _ in rows)
    return [
        a
        for a, day in rows
        if day >= month_start and a > median * LARGE_EXPENSE_FACTOR
    ]


async def _monthly_regular_total(session: AsyncSession, user: User) -> Decimal:
    rows = await session.execute(
        select(RegularPayment.amount, RegularPayment.period).where(
            RegularPayment.user_id == user.id, RegularPayment.is_active
        )
    )
    total = Decimal("0")
    for amount, period in rows:
        # в месяце в среднем 52/12 недель
        total += amount * 52 / 12 if period == PaymentPeriod.WEEKLY else amount
    return total


async def build_snapshot(
    session: AsyncSession, user: User, today: dt.date
) -> FinanceSnapshot:
    """Агрегаты за текущий месяц и прошлый месяц для сравнения."""
    month_start, month_end = analytics.month_bounds(today)
    prev_start, prev_end = analytics.month_bounds(
        month_start - dt.timedelta(days=1)
    )
    summary = await analytics.summary(session, user, month_start, month_end)
    count = await session.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(
            *_personal(user),
            Transaction.date >= month_start,
            Transaction.date <= month_end,
        )
    )
    return FinanceSnapshot(
        income=summary.income,
        expense=summary.expense,
        transactions_count=count,
        expense_by_category=await _expenses_by_category(
            session, user, month_start, month_end
        ),
        prev_expense_by_category=await _expenses_by_category(
            session, user, prev_start, prev_end
        ),
        large_expenses=await _large_expenses(
            session, user, month_start, today
        ),
        monthly_regular_total=await _monthly_regular_total(session, user),
    )


def build_prompt(
    snapshot: FinanceSnapshot, recommendations: list[Recommendation]
) -> str:
    """Сводка для LLM: только агрегаты, без имён, логинов, названий."""
    data = {
        "доход_за_месяц": str(snapshot.income),
        "расход_за_месяц": str(snapshot.expense),
        "норма_сбережений_проц": (
            round(snapshot.savings_rate, 1)
            if snapshot.savings_rate is not None
            else None
        ),
        "расходы_по_категориям": {
            k: str(v) for k, v in sorted(snapshot.expense_by_category.items())
        },
        "расходы_по_категориям_прошлый_месяц": {
            k: str(v)
            for k, v in sorted(snapshot.prev_expense_by_category.items())
        },
        "регулярные_платежи_в_месяц": str(
            snapshot.monthly_regular_total.quantize(Decimal("0.01"))
        ),
        "крупные_траты": [str(a) for a in snapshot.large_expenses],
        "сработавшие_правила": [r.code for r in recommendations],
    }
    return "Сводка финансов пользователя:\n" + json.dumps(
        data, ensure_ascii=False, indent=1
    )


async def _llm_advice(
    redis: Redis, user: User, llm: LLMClient, prompt: str
) -> str | None:
    """Текст от LLM с кэшем в Redis; None при любой ошибке."""
    settings = get_settings()
    key = (
        f"advice:{user.id}:{hashlib.sha256(prompt.encode()).hexdigest()[:16]}"
    )
    cached = await redis.get(key)
    if cached is not None:
        return cached
    try:
        text = await asyncio.wait_for(
            llm.generate_advice(prompt), settings.llm_timeout_seconds
        )
    except (LLMError, TimeoutError) as exc:
        logger.warning("LLM advice failed, falling back to rules: %s", exc)
        return None
    await redis.set(key, text, ex=settings.advice_cache_seconds)
    return text


async def get_recommendations(
    session: AsyncSession,
    redis: Redis,
    user: User,
    llm: LLMClient | None,
    today: dt.date | None = None,
) -> AdviceResponse:
    """Рекомендации по правилам и, если настроен LLM, его советы."""
    today = today or dt.date.today()
    month_start, month_end = analytics.month_bounds(today)
    snapshot = await build_snapshot(session, user, today)
    recommendations = evaluate(snapshot)

    advice_text = "\n".join(r.message for r in recommendations)
    source = "rules"
    if llm is not None and snapshot.transactions_count > 0:
        text = await _llm_advice(
            redis, user, llm, build_prompt(snapshot, recommendations)
        )
        if text is not None:
            advice_text, source = text, "llm"

    return AdviceResponse(
        period_start=month_start,
        period_end=month_end,
        metrics=await analytics.summary(session, user, month_start, month_end),
        recommendations=[
            RecommendationRead.model_validate(r) for r in recommendations
        ],
        advice_text=advice_text,
        source=source,
    )
