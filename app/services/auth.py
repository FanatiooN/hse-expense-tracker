"""Регистрация, вход и работа с токенами.

Refresh-токены хранятся в Redis как белый список: refresh:{jti} ->
user_id. Набор user_refresh:{user_id} нужен, чтобы отозвать все токены
при смене пароля.
"""

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.errors import BadRequestError, ConflictError, UnauthorizedError
from app.models import User
from app.schemas.auth import PasswordChange, TokenPair
from app.schemas.user import UserCreate


def _refresh_key(jti: str) -> str:
    return f"refresh:{jti}"


def _user_tokens_key(user_id: int) -> str:
    return f"user_refresh:{user_id}"


async def register(session: AsyncSession, data: UserCreate) -> User:
    """Создаёт пользователя; логин должен быть свободен."""
    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        login=data.login,
        password_hash=security.hash_password(data.password),
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("Login already taken") from exc
    return user


async def authenticate(
    session: AsyncSession, login: str, password: str
) -> User:
    """Возвращает пользователя при верных логине и пароле."""
    user = await session.scalar(select(User).where(User.login == login))
    if user is None or not security.verify_password(
        password, user.password_hash
    ):
        raise UnauthorizedError("Incorrect login or password")
    return user


async def issue_tokens(redis: Redis, user_id: int) -> TokenPair:
    """Выдаёт новую пару токенов и запоминает refresh в Redis."""
    refresh, jti, ttl = security.create_refresh_token(user_id)
    await redis.set(_refresh_key(jti), user_id, ex=ttl)
    await redis.sadd(_user_tokens_key(user_id), jti)
    return TokenPair(
        access_token=security.create_access_token(user_id),
        refresh_token=refresh,
    )


async def refresh_tokens(redis: Redis, refresh_token: str) -> TokenPair:
    """Выдаёт новую пару токенов, старый refresh отзывается."""
    payload = security.decode_token(refresh_token, security.REFRESH)
    user_id = await redis.getdel(_refresh_key(payload["jti"]))
    if user_id is None:
        raise UnauthorizedError("Refresh token revoked")
    await redis.srem(_user_tokens_key(int(user_id)), payload["jti"])
    return await issue_tokens(redis, int(user_id))


async def logout(redis: Redis, refresh_token: str) -> None:
    """Отзывает refresh-токен."""
    payload = security.decode_token(refresh_token, security.REFRESH)
    await redis.delete(_refresh_key(payload["jti"]))
    await redis.srem(_user_tokens_key(int(payload["sub"])), payload["jti"])


async def revoke_all(redis: Redis, user_id: int) -> None:
    """Отзывает все refresh-токены пользователя."""
    jtis = await redis.smembers(_user_tokens_key(user_id))
    if jtis:
        await redis.delete(*(_refresh_key(j) for j in jtis))
    await redis.delete(_user_tokens_key(user_id))


async def change_password(
    session: AsyncSession, redis: Redis, user: User, data: PasswordChange
) -> None:
    """Меняет пароль и завершает все сессии пользователя."""
    if not security.verify_password(data.old_password, user.password_hash):
        raise BadRequestError("Old password is incorrect")
    user.password_hash = security.hash_password(data.new_password)
    await session.commit()
    await revoke_all(redis, user.id)
