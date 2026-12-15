"""Схемы категорий."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.enums import CategoryKind

CategoryName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
]


class CategoryCreate(BaseModel):
    name: CategoryName
    kind: CategoryKind


class CategoryUpdate(BaseModel):
    name: CategoryName


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: CategoryKind
    is_system: bool
