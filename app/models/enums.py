"""Перечисления предметной области."""

from enum import StrEnum

import sqlalchemy as sa


class CategoryKind(StrEnum):
    """Тип категории — определяет, доход это или расход."""

    INCOME = "income"
    EXPENSE = "expense"


class GroupRole(StrEnum):
    OWNER = "owner"
    MEMBER = "member"


class PaymentPeriod(StrEnum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"


def enum_column(enum_cls: type[StrEnum]) -> sa.Enum:
    """Хранит перечисление как varchar с CHECK-ограничением по значениям."""
    return sa.Enum(
        enum_cls,
        native_enum=False,
        length=16,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
        create_constraint=True,
    )
