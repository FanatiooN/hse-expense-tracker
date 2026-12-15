"""Подключение к Redis."""

from redis.asyncio import Redis


def create_redis(url: str) -> Redis:
    """Создаёт асинхронный клиент Redis, ответы приходят строками."""
    return Redis.from_url(url, decode_responses=True)
