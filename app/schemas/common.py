"""Общие схемы: идентификаторы, пагинация и денежные суммы."""

from decimal import Decimal
from typing import Annotated

from fastapi import Path, Query
from pydantic import AfterValidator, BaseModel, Field

CENT = Decimal("0.01")

# Первичные ключи в PostgreSQL — integer (int4). Больший id база не
# примет и упадёт с 500, поэтому такие значения отсекаются на входе
# ошибкой 422.
MAX_ID = 2**31 - 1
Id = Annotated[int, Field(ge=1, le=MAX_ID)]
PathId = Annotated[int, Path(ge=1, le=MAX_ID)]


# Положительная сумма с точностью до копеек; приводим к двум знакам,
# чтобы ответ был единообразным
Money = Annotated[
    Decimal,
    Field(gt=0, max_digits=12, decimal_places=2),
    AfterValidator(lambda v: v.quantize(CENT)),
]

# Граница суммы в фильтре: неотрицательная и помещается в колонку
# Numeric(12, 2)
AmountBound = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]

# С таким пределом смещение (page - 1) * size гарантированно помещается
# в bigint
MAX_PAGE = 1_000_000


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
    page: Annotated[
        int, Query(ge=1, le=MAX_PAGE, description="Номер страницы")
    ] = 1,
    size: Annotated[
        int, Query(ge=1, le=100, description="Размер страницы")
    ] = 20,
) -> PageParams:
    """Зависимость: параметры пагинации из query-строки."""
    return PageParams(page=page, size=size)
