"""Схемы аналитики."""

import datetime as dt
from decimal import Decimal

from pydantic import BaseModel, model_validator

from app.models.enums import CategoryKind


class PeriodQuery(BaseModel):
    """Период отчёта; по умолчанию — текущий календарный месяц."""

    date_from: dt.date | None = None
    date_to: dt.date | None = None

    @model_validator(mode="after")
    def check_order(self) -> "PeriodQuery":
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must not be later than date_to")
        return self


class Summary(BaseModel):
    date_from: dt.date
    date_to: dt.date
    income: Decimal
    expense: Decimal
    balance: Decimal
    # доля сбережений от дохода в процентах; None, если доходов не было
    savings_rate: float | None


class CategoryShare(BaseModel):
    category_id: int
    name: str
    total: Decimal
    share: float


class ByCategory(BaseModel):
    kind: CategoryKind
    total: Decimal
    items: list[CategoryShare]


class PeriodPoint(BaseModel):
    period_start: dt.date
    income: Decimal
    expense: Decimal


class ByPeriod(BaseModel):
    period: str
    items: list[PeriodPoint]


class MemberTotal(BaseModel):
    user_id: int
    login: str
    income: Decimal
    expense: Decimal


class GroupAnalytics(BaseModel):
    group_id: int
    summary: Summary
    by_category: list[CategoryShare]
    by_member: list[MemberTotal]
    by_month: list[PeriodPoint]
