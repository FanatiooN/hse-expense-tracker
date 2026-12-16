"""Схемы пользователя."""

import re
from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
]
Login = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]{3,32}$")]
Password = Annotated[str, Field(min_length=8, max_length=128)]


def validate_password_strength(value: str) -> str:
    """Пароль должен содержать хотя бы одну букву и одну цифру."""
    if not re.search(r"[^\W\d_]", value) or not re.search(r"\d", value):
        raise ValueError("Password must contain a letter and a digit")
    return value


class UserCreate(BaseModel):
    first_name: Name
    last_name: Name
    login: Login
    password: Password

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)


class UserUpdate(BaseModel):
    first_name: Name | None = None
    last_name: Name | None = None

    @model_validator(mode="after")
    def not_empty(self) -> "UserUpdate":
        if self.first_name is None and self.last_name is None:
            raise ValueError("Nothing to update")
        return self


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    login: str
    created_at: datetime
