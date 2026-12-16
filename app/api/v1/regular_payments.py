"""Регулярные платежи (подписки, аренда, связь) с напоминаниями."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUser, RedisDep, SessionDep
from app.schemas.common import Page, PageParams, PathId, page_params
from app.schemas.regular_payment import (
    RegularPaymentCreate,
    RegularPaymentRead,
    RegularPaymentUpdate,
)
from app.services import regular_payments

router = APIRouter(prefix="/regular-payments", tags=["regular payments"])


@router.get("", response_model=Page[RegularPaymentRead])
async def list_payments(
    user: CurrentUser,
    session: SessionDep,
    page: Annotated[PageParams, Depends(page_params)],
):
    """Регулярные платежи пользователя, ближайшие первыми."""
    items, total = await regular_payments.list_payments(session, user, page)
    return Page(items=items, total=total, page=page.page, size=page.size)


@router.post(
    "", response_model=RegularPaymentRead, status_code=status.HTTP_201_CREATED
)
async def create_payment(
    data: RegularPaymentCreate,
    user: CurrentUser,
    session: SessionDep,
    redis: RedisDep,
):
    """Создание платежа; напоминание придёт накануне next_date."""
    return await regular_payments.create_payment(session, redis, user, data)


@router.get("/{payment_id}", response_model=RegularPaymentRead)
async def get_payment(
    payment_id: PathId, user: CurrentUser, session: SessionDep
):
    return await regular_payments.get_payment(session, user, payment_id)


@router.patch("/{payment_id}", response_model=RegularPaymentRead)
async def update_payment(
    payment_id: PathId,
    data: RegularPaymentUpdate,
    user: CurrentUser,
    session: SessionDep,
    redis: RedisDep,
):
    """Изменение платежа; таймер напоминания переставляется."""
    return await regular_payments.update_payment(
        session, redis, user, payment_id, data
    )


@router.delete("/{payment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_payment(
    payment_id: PathId, user: CurrentUser, session: SessionDep, redis: RedisDep
) -> None:
    await regular_payments.delete_payment(session, redis, user, payment_id)
