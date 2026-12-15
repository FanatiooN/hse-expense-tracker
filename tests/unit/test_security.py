from datetime import timedelta

import pytest

from app.core.errors import UnauthorizedError
from app.core.security import (
    ACCESS,
    REFRESH,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    hashed = hash_password("secret123")
    assert hashed != "secret123"
    assert verify_password("secret123", hashed)
    assert not verify_password("secret124", hashed)


def test_long_password_is_supported():
    # bcrypt сам по себе обрезает пароли длиннее 72 байт
    long_a = "я" * 60 + "1"
    long_b = "я" * 60 + "2"
    assert not verify_password(long_b, hash_password(long_a))


def test_access_token_roundtrip():
    token = create_access_token(5)
    assert decode_token(token, ACCESS)["sub"] == "5"


def test_refresh_token_has_jti():
    token, jti, ttl = create_refresh_token(7)
    payload = decode_token(token, REFRESH)
    assert payload["jti"] == jti
    assert payload["sub"] == "7"
    assert ttl == 7 * 24 * 3600


def test_wrong_token_type_rejected():
    token, _, _ = create_refresh_token(1)
    with pytest.raises(UnauthorizedError):
        decode_token(token, ACCESS)


def test_expired_token_rejected():
    token = create_access_token(1, expires_delta=timedelta(seconds=-1))
    with pytest.raises(UnauthorizedError):
        decode_token(token, ACCESS)


def test_garbage_token_rejected():
    with pytest.raises(UnauthorizedError):
        decode_token("not-a-token", ACCESS)
