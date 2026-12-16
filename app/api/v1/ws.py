"""Уведомления в реальном времени через WebSocket."""

import asyncio
import contextlib

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from redis.asyncio.client import PubSub

from app.core.errors import UnauthorizedError
from app.core.security import ACCESS, decode_token
from app.services.notifications import channel

router = APIRouter(tags=["notifications"])


async def _forward(pubsub: PubSub, websocket: WebSocket) -> None:
    async for message in pubsub.listen():
        if message["type"] == "message":
            await websocket.send_text(message["data"])


async def _wait_disconnect(websocket: WebSocket) -> None:
    # клиент молчит; цикл нужен, чтобы сразу заметить отключение
    with contextlib.suppress(WebSocketDisconnect):
        while True:
            await websocket.receive_text()


@router.websocket("/ws/notifications")
async def notifications_ws(websocket: WebSocket, token: str = Query()):
    """Пересылает клиенту уведомления из канала Redis.

    Канал у каждого пользователя свой: notifications:{user_id}.

    Браузер не умеет передавать заголовок Authorization при открытии
    WebSocket, поэтому access-токен передаётся в query-параметре token.
    """
    try:
        user_id = int(decode_token(token, ACCESS)["sub"])
    except UnauthorizedError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    pubsub = websocket.app.state.redis.pubsub()
    await pubsub.subscribe(channel(user_id))
    tasks = {
        asyncio.create_task(_forward(pubsub, websocket)),
        asyncio.create_task(_wait_disconnect(websocket)),
    }
    try:
        _, pending = await asyncio.wait(
            tasks, return_when=asyncio.FIRST_COMPLETED
        )
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
    finally:
        await pubsub.aclose()
