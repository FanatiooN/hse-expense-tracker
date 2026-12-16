"""Хэширование паролей и JWT-токены."""

import base64
import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.errors import UnauthorizedError

ACCESS = "access"
REFRESH = "refresh"


def _prepare(password: str) -> bytes:
    # bcrypt учитывает только первые 72 байта, поэтому сначала сжимаем
    # пароль через SHA-256
    return base64.b64encode(hashlib.sha256(password.encode()).digest())


def hash_password(password: str) -> str:
    """Возвращает bcrypt-хэш пароля."""
    salt = bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)
    return bcrypt.hashpw(_prepare(password), salt).decode()


def verify_password(password: str, password_hash: str) -> bool:
    """Проверяет пароль по хэшу."""
    return bcrypt.checkpw(_prepare(password), password_hash.encode())


def _encode(payload: dict) -> str:
    settings = get_settings()
    return jwt.encode(
        payload, settings.secret_key, algorithm=settings.jwt_algorithm
    )


def create_access_token(
    user_id: int, expires_delta: timedelta | None = None
) -> str:
    """Короткоживущий токен для доступа к API."""
    now = datetime.now(UTC)
    delta = expires_delta or timedelta(
        minutes=get_settings().access_token_minutes
    )
    return _encode(
        {"sub": str(user_id), "type": ACCESS, "iat": now, "exp": now + delta}
    )


def create_refresh_token(
    user_id: int, expires_delta: timedelta | None = None
) -> tuple[str, str, int]:
    """Токен обновления: (токен, jti, срок жизни в секундах)."""
    now = datetime.now(UTC)
    delta = expires_delta or timedelta(days=get_settings().refresh_token_days)
    jti = uuid.uuid4().hex
    token = _encode(
        {
            "sub": str(user_id),
            "type": REFRESH,
            "jti": jti,
            "iat": now,
            "exp": now + delta,
        }
    )
    return token, jti, int(delta.total_seconds())


def decode_token(token: str, expected_type: str) -> dict:
    """Проверяет подпись, срок действия и тип токена."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid token") from exc
    if payload.get("type") != expected_type or "sub" not in payload:
        raise UnauthorizedError("Invalid token")
    return payload
