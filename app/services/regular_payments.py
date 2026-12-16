"""Регулярные платежи: CRUD и таймеры напоминаний в Redis."""

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import BadRequestError, NotFoundError
from app.models import Category, CategoryKind, RegularPayment, User
from app.schemas.common import PageParams
from app.schemas.regular_payment import (
    RegularPaymentCreate,
    RegularPaymentUpdate,
)
from app.services.categories import get_available_category
from app.services.reminders import schedule, unschedule


async def _expense_category(
    session: AsyncSession, user: User, category_id: int
) -> Category:
    category = await get_available_category(session, user, category_id)
    if category.kind != CategoryKind.EXPENSE:
        raise BadRequestError("Regular payment must use an expense category")
    return category


async def list_payments(
    session: AsyncSession, user: User, page: PageParams
) -> tuple[list[RegularPayment], int]:
    where = RegularPayment.user_id == user.id
    total = await session.scalar(
        select(func.count()).select_from(RegularPayment).where(where)
    )
    rows = await session.scalars(
        select(RegularPayment)
        .where(where)
        .order_by(RegularPayment.next_date, RegularPayment.id)
        .offset(page.offset)
        .limit(page.size)
    )
    return list(rows), total


async def get_payment(
    session: AsyncSession, user: User, payment_id: int
) -> RegularPayment:
    payment = await session.get(RegularPayment, payment_id)
    if payment is None or payment.user_id != user.id:
        raise NotFoundError("Regular payment not found")
    return payment


async def create_payment(
    session: AsyncSession, redis: Redis, user: User, data: RegularPaymentCreate
) -> RegularPayment:
    payment = RegularPayment(
        user_id=user.id,
        category=await _expense_category(session, user, data.category_id),
        title=data.title,
        amount=data.amount,
        period=data.period,
        next_date=data.next_date,
        is_active=True,
    )
    session.add(payment)
    await session.commit()
    await session.refresh(payment)
    await schedule(redis, payment, get_settings().reminder_hour_utc)
    return payment


async def update_payment(
    session: AsyncSession,
    redis: Redis,
    user: User,
    payment_id: int,
    data: RegularPaymentUpdate,
) -> RegularPayment:
    payment = await get_payment(session, user, payment_id)
    changes = data.model_dump(exclude_none=True)
    if "category_id" in changes:
        payment.category = await _expense_category(
            session, user, changes.pop("category_id")
        )
    for field, value in changes.items():
        setattr(payment, field, value)
    await session.commit()
    await session.refresh(payment)
    await schedule(redis, payment, get_settings().reminder_hour_utc)
    return payment


async def delete_payment(
    session: AsyncSession, redis: Redis, user: User, payment_id: int
) -> None:
    payment = await get_payment(session, user, payment_id)
    await session.delete(payment)
    await session.commit()
    await unschedule(redis, payment_id)
