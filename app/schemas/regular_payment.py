"""Схемы регулярных платежей."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.models.enums import PaymentPeriod
from app.schemas.category import CategoryRead
from app.schemas.common import Id, Money
from app.schemas.transaction import Title


def _not_in_past(value: dt.date | None) -> dt.date | None:
    if value is not None and value < dt.date.today():
        raise ValueError("next_date must not be in the past")
    return value


class RegularPaymentCreate(BaseModel):
    title: Title
    amount: Money
    category_id: Id
    period: PaymentPeriod
    next_date: dt.date

    @field_validator("next_date")
    @classmethod
    def next_date_not_in_past(cls, value: dt.date) -> dt.date:
        return _not_in_past(value)


class RegularPaymentUpdate(BaseModel):
    """Частичное обновление; is_active=false приостанавливает напоминания."""

    title: Title | None = None
    amount: Money | None = None
    category_id: Id | None = None
    period: PaymentPeriod | None = None
    next_date: dt.date | None = None
    is_active: bool | None = None

    @field_validator("next_date")
    @classmethod
    def next_date_not_in_past(cls, value: dt.date | None) -> dt.date | None:
        return _not_in_past(value)

    @model_validator(mode="after")
    def not_empty(self) -> "RegularPaymentUpdate":
        if all(getattr(self, f) is None for f in self.model_fields_set):
            raise ValueError("Nothing to update")
        return self


class RegularPaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    amount: Money
    category: CategoryRead
    period: PaymentPeriod
    next_date: dt.date
    is_active: bool
    created_at: dt.datetime
