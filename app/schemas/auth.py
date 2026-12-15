"""Схемы аутентификации."""

from pydantic import BaseModel, field_validator, model_validator

from app.schemas.user import Password, validate_password_strength


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class PasswordChange(BaseModel):
    old_password: str
    new_password: Password

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @model_validator(mode="after")
    def differs(self) -> "PasswordChange":
        if self.old_password == self.new_password:
            raise ValueError("New password must differ from the old one")
        return self
