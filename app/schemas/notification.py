"""Схемы уведомлений."""

import datetime as dt

from pydantic import BaseModel, ConfigDict


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    message: str
    regular_payment_id: int | None
    is_read: bool
    created_at: dt.datetime


class ReadAllResult(BaseModel):
    updated: int
