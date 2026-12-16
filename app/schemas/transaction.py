"""Схемы транзакций."""

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.models.enums import CategoryKind
from app.schemas.category import CategoryRead
from app.schemas.common import AmountBound, Id, Money

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]


class TransactionCreate(BaseModel):
    title: Title
    amount: Money
    date: dt.date
    category_id: Id
    group_id: Id | None = None


class TransactionUpdate(BaseModel):
    """Частичное обновление. Перенести транзакцию в другую группу нельзя."""

    title: Title | None = None
    amount: Money | None = None
    date: dt.date | None = None
    category_id: Id | None = None

    @model_validator(mode="after")
    def not_empty(self) -> "TransactionUpdate":
        if not self.model_fields_set or all(
            getattr(self, f) is None for f in self.model_fields_set
        ):
            raise ValueError("Nothing to update")
        return self


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    amount: Decimal
    date: dt.date
    kind: CategoryKind
    category: CategoryRead
    group_id: int | None
    user_id: int
    created_at: dt.datetime


SortField = Literal["-date", "date", "amount", "-amount", "category"]


class TransactionFilters(BaseModel):
    """Фильтры и сортировка списка транзакций (query-параметры)."""

    kind: CategoryKind | None = None
    category_id: Id | None = None
    group_id: Id | None = None
    date_from: dt.date | None = None
    date_to: dt.date | None = None
    min_amount: AmountBound | None = None
    max_amount: AmountBound | None = None
    sort: SortField = "-date"

    @model_validator(mode="after")
    def check_ranges(self) -> "TransactionFilters":
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must not be later than date_to")
        if (
            self.min_amount is not None
            and self.max_amount is not None
            and self.min_amount > self.max_amount
        ):
            raise ValueError("min_amount must not exceed max_amount")
        return self
