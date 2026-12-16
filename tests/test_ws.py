"""WebSocket проверяется синхронным TestClient в отдельном потоке.

У TestClient свой event loop, поэтому приложение создаётся с lifespan
(своё подключение к Redis), а в Redis пишем синхронным клиентом.
"""

import asyncio
import json
import time

import pytest
from redis import Redis
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.core.security import create_access_token, create_refresh_token
from app.main import create_app

CHANNEL = "notifications:42"


def wait_subscribers(redis: Redis, expected: int) -> None:
    for _ in range(100):
        if redis.pubsub_numsub(CHANNEL)[0][1] == expected:
            return
        time.sleep(0.02)
    raise AssertionError(f"expected {expected} subscribers on {CHANNEL}")


def receive_published(token: str, payload: dict) -> dict:
    redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    try:
        with TestClient(create_app()) as client:
            with client.websocket_connect(
                f"/api/v1/ws/notifications?token={token}"
            ) as ws:
                wait_subscribers(redis, 1)
                redis.publish(CHANNEL, json.dumps(payload, ensure_ascii=False))
                received = ws.receive_json()
            # после отключения клиента сервер отписывается от канала
            wait_subscribers(redis, 0)
        return received
    finally:
        redis.close()


def connect_with(token: str) -> int:
    with TestClient(create_app()) as client:
        with pytest.raises(WebSocketDisconnect) as exc:
            with client.websocket_connect(
                f"/api/v1/ws/notifications?token={token}"
            ) as ws:
                ws.receive_text()
    return exc.value.code


async def test_forwards_published_notification():
    payload = {"id": 1, "message": "Скоро платёж «Интернет»"}
    token = create_access_token(42)
    assert (
        await asyncio.to_thread(receive_published, token, payload) == payload
    )


@pytest.mark.parametrize(
    "token",
    ["garbage", create_refresh_token(42)[0]],
    ids=["invalid", "refresh-token"],
)
async def test_rejects_bad_token(token):
    assert await asyncio.to_thread(connect_with, token) == 1008
