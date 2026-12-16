"""Общие зависимости эндпоинтов."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnauthorizedError
from app.core.security import ACCESS, decode_token
from app.db.session import get_session
from app.models import User
from app.services.llm.base import LLMClient

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login", auto_error=False
)


def get_redis(request: Request) -> Redis:
    """Клиент Redis, созданный при старте приложения."""
    return request.app.state.redis


def get_llm(request: Request) -> LLMClient | None:
    """Клиент LLM или None, если провайдер не настроен."""
    return request.app.state.llm


SessionDep = Annotated[AsyncSession, Depends(get_session)]
RedisDep = Annotated[Redis, Depends(get_redis)]
LLMDep = Annotated[LLMClient | None, Depends(get_llm)]


async def get_current_user(
    session: SessionDep, token: Annotated[str | None, Depends(oauth2_scheme)]
) -> User:
    """Пользователь из access-токена в заголовке Authorization."""
    if token is None:
        raise UnauthorizedError("Not authenticated")
    payload = decode_token(token, ACCESS)
    user = await session.get(User, int(payload["sub"]))
    if user is None:
        raise UnauthorizedError("User not found")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
