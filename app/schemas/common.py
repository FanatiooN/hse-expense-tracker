"""Общие схемы: пагинация и денежные суммы."""

from decimal import Decimal
from typing import Annotated

from fastapi import Query
from pydantic import AfterValidator, BaseModel, Field

CENT = Decimal("0.01")

# Положительная сумма с точностью до копеек; приводим к двум знакам, чтобы ответ был единообразным
Money = Annotated[
    Decimal,
    Field(gt=0, max_digits=12, decimal_places=2),
    AfterValidator(lambda v: v.quantize(CENT)),
]


class Page[T](BaseModel):
    """Страница списка."""

    items: list[T]
    total: int
    page: int
    size: int


class PageParams(BaseModel):
    page: int
    size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


def page_params(
    page: Annotated[int, Query(ge=1, description="Номер страницы")] = 1,
    size: Annotated[int, Query(ge=1, le=100, description="Размер страницы")] = 20,
) -> PageParams:
    """Зависимость: параметры пагинации из query-строки."""
    return PageParams(page=page, size=size)
