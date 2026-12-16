"""Уведомления: создание, публикация в Redis и чтение пользователем."""

import json

from redis.asyncio import Redis
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models import Notification, RegularPayment, User
from app.schemas.common import PageParams


def channel(user_id: int) -> str:
    """Канал pub/sub, который слушает WebSocket пользователя."""
    return f"notifications:{user_id}"


def reminder_text(payment: RegularPayment) -> str:
    return (
        f"Скоро платёж «{payment.title}» "
        f"({payment.next_date:%d.%m.%Y}) — {payment.amount:.2f}"
    )


async def create_reminder_notification(
    session: AsyncSession, payment: RegularPayment
) -> Notification:
    note = Notification(
        user_id=payment.user_id,
        regular_payment_id=payment.id,
        message=reminder_text(payment),
        is_read=False,
    )
    session.add(note)
    await session.flush()
    await session.refresh(note)
    return note


def notification_payload(note: Notification) -> dict:
    return {
        "id": note.id,
        "message": note.message,
        "regular_payment_id": note.regular_payment_id,
        "created_at": note.created_at.isoformat(),
    }


async def publish(redis: Redis, note: Notification) -> None:
    payload = json.dumps(notification_payload(note), ensure_ascii=False)
    await redis.publish(channel(note.user_id), payload)


async def list_notifications(
    session: AsyncSession, user: User, is_read: bool | None, page: PageParams
) -> tuple[list[Notification], int]:
    query = select(Notification).where(Notification.user_id == user.id)
    if is_read is not None:
        query = query.where(Notification.is_read == is_read)
    total = await session.scalar(
        select(func.count()).select_from(query.subquery())
    )
    rows = await session.scalars(
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(page.offset)
        .limit(page.size)
    )
    return list(rows), total


async def mark_read(
    session: AsyncSession, user: User, notification_id: int
) -> Notification:
    note = await session.get(Notification, notification_id)
    if note is None or note.user_id != user.id:
        raise NotFoundError("Notification not found")
    note.is_read = True
    await session.commit()
    return note


async def mark_all_read(session: AsyncSession, user: User) -> int:
    result = await session.execute(
        update(Notification)
        .where(
            Notification.user_id == user.id, Notification.is_read.is_(False)
        )
        .values(is_read=True)
    )
    await session.commit()
    return result.rowcount
