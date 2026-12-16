"""Аналитика личных финансов и рекомендации."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, LLMDep, RedisDep, SessionDep
from app.models import CategoryKind
from app.schemas.advice import AdviceResponse
from app.schemas.analytics import ByCategory, ByPeriod, PeriodQuery, Summary
from app.services import analytics
from app.services.advice.service import get_recommendations

router = APIRouter(prefix="/analytics", tags=["analytics"])

PeriodDep = Annotated[PeriodQuery, Query()]


@router.get("/summary", response_model=Summary)
async def get_summary(
    user: CurrentUser, session: SessionDep, dates: PeriodDep
):
    """Доходы, расходы, баланс и норма сбережений за период."""
    date_from, date_to = analytics.resolve_period(
        dates.date_from, dates.date_to
    )
    return await analytics.summary(session, user, date_from, date_to)


@router.get("/by-category", response_model=ByCategory)
async def get_by_category(
    user: CurrentUser,
    session: SessionDep,
    dates: PeriodDep,
    kind: CategoryKind = CategoryKind.EXPENSE,
):
    """Суммы и доли по категориям — данные для круговой диаграммы."""
    date_from, date_to = analytics.resolve_period(
        dates.date_from, dates.date_to
    )
    return await analytics.by_category(session, user, kind, date_from, date_to)


@router.get("/by-period", response_model=ByPeriod)
async def get_by_period(
    user: CurrentUser,
    session: SessionDep,
    dates: PeriodDep,
    step: Annotated[analytics.Period, Query(alias="period")] = "month",
):
    """Доходы и расходы по дням, неделям или месяцам."""
    date_from, date_to = analytics.resolve_period(
        dates.date_from, dates.date_to
    )
    return await analytics.by_period(session, user, step, date_from, date_to)


@router.get("/recommendations", response_model=AdviceResponse)
async def recommendations(
    user: CurrentUser, session: SessionDep, redis: RedisDep, llm: LLMDep
):
    """Персональные финансовые рекомендации за текущий месяц.

    Рекомендации считаются по правилам; если настроен LLM-провайдер,
    текст советов пишет модель (поле source = "llm").
    """
    return await get_recommendations(session, redis, user, llm)
