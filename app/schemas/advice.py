"""Схемы рекомендаций."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.analytics import Summary


class RecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    severity: Literal["info", "warning", "critical"]
    title: str
    message: str


class AdviceResponse(BaseModel):
    period_start: dt.date
    period_end: dt.date
    metrics: Summary
    recommendations: list[RecommendationRead]
    advice_text: str
    # откуда взят advice_text: шаблоны по правилам или ответ LLM
    source: Literal["rules", "llm"]
