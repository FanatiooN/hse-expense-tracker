"""Регистрация, вход и токены."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, RedisDep, SessionDep
from app.schemas.auth import PasswordChange, RefreshRequest, TokenPair
from app.schemas.user import UserCreate, UserRead
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register", response_model=UserRead, status_code=status.HTTP_201_CREATED
)
async def register(data: UserCreate, session: SessionDep):
    """Регистрация нового пользователя."""
    return await auth.register(session, data)


@router.post("/login", response_model=TokenPair)
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
    redis: RedisDep,
):
    """Вход по логину и паролю (form-data: username, password)."""
    user = await auth.authenticate(session, form.username, form.password)
    return await auth.issue_tokens(redis, user.id)


@router.post("/refresh", response_model=TokenPair)
async def refresh(data: RefreshRequest, redis: RedisDep):
    """Обновление пары токенов по refresh-токену."""
    return await auth.refresh_tokens(redis, data.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshRequest, redis: RedisDep) -> None:
    """Выход: refresh-токен перестаёт действовать."""
    await auth.logout(redis, data.refresh_token)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    data: PasswordChange,
    user: CurrentUser,
    session: SessionDep,
    redis: RedisDep,
) -> None:
    """Смена пароля; все выданные refresh-токены отзываются."""
    await auth.change_password(session, redis, user, data)
