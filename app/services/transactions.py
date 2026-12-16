"""Транзакции: личные (group_id IS NULL) и общие транзакции групп."""

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.core.errors import NotFoundError
from app.models import Category, Transaction, User
from app.schemas.common import PageParams
from app.schemas.transaction import (
    TransactionCreate,
    TransactionFilters,
    TransactionUpdate,
)
from app.services.categories import get_available_category
from app.services.groups import get_group_for_member, get_membership

SORTING = {
    "-date": (Transaction.date.desc(),),
    "date": (Transaction.date.asc(),),
    "amount": (Transaction.amount.asc(),),
    "-amount": (Transaction.amount.desc(),),
    "category": (Category.name.asc(),),
}


async def build_query(
    session: AsyncSession, user: User, filters: TransactionFilters
) -> Select:
    """Запрос транзакций по фильтрам; общий для списка и экспорта."""
    query = select(Transaction).join(Transaction.category)
    if filters.group_id is not None:
        await get_group_for_member(session, user, filters.group_id)
        query = query.where(Transaction.group_id == filters.group_id)
    else:
        query = query.where(
            Transaction.user_id == user.id, Transaction.group_id.is_(None)
        )

    if filters.kind is not None:
        query = query.where(Category.kind == filters.kind)
    if filters.category_id is not None:
        query = query.where(Transaction.category_id == filters.category_id)
    if filters.date_from is not None:
        query = query.where(Transaction.date >= filters.date_from)
    if filters.date_to is not None:
        query = query.where(Transaction.date <= filters.date_to)
    if filters.min_amount is not None:
        query = query.where(Transaction.amount >= filters.min_amount)
    if filters.max_amount is not None:
        query = query.where(Transaction.amount <= filters.max_amount)
    return query


def _ordered(query: Select, sort: str) -> Select:
    # id в конце — стабильный порядок при одинаковых значениях, иначе
    # страницы «плывут»
    return query.options(contains_eager(Transaction.category)).order_by(
        *SORTING[sort], Transaction.id.desc()
    )


async def list_transactions(
    session: AsyncSession,
    user: User,
    filters: TransactionFilters,
    page: PageParams,
) -> tuple[list[Transaction], int]:
    query = await build_query(session, user, filters)
    total = await session.scalar(
        select(func.count()).select_from(query.subquery())
    )
    rows = await session.scalars(
        _ordered(query, filters.sort).offset(page.offset).limit(page.size)
    )
    return list(rows), total


async def export_transactions(
    session: AsyncSession, user: User, filters: TransactionFilters
) -> list[Transaction]:
    """Все транзакции по фильтрам, без пагинации."""
    query = await build_query(session, user, filters)
    return list(await session.scalars(_ordered(query, filters.sort)))


async def get_transaction(
    session: AsyncSession, user: User, transaction_id: int
) -> Transaction:
    """Своя запись или запись группы, где пользователь участник."""
    tx = await session.get(Transaction, transaction_id)
    if tx is None:
        raise NotFoundError("Transaction not found")
    if tx.user_id == user.id:
        return tx
    if tx.group_id is not None and await get_membership(
        session, tx.group_id, user.id
    ):
        return tx
    raise NotFoundError("Transaction not found")


async def _get_own(
    session: AsyncSession, user: User, transaction_id: int
) -> Transaction:
    """Изменять и удалять транзакцию может только её автор."""
    tx = await session.get(Transaction, transaction_id)
    if tx is None or tx.user_id != user.id:
        raise NotFoundError("Transaction not found")
    return tx


async def create_transaction(
    session: AsyncSession, user: User, data: TransactionCreate
) -> Transaction:
    category = await get_available_category(session, user, data.category_id)
    if data.group_id is not None:
        await get_group_for_member(session, user, data.group_id)
    tx = Transaction(
        user_id=user.id,
        category=category,
        group_id=data.group_id,
        title=data.title,
        amount=data.amount,
        date=data.date,
    )
    session.add(tx)
    await session.commit()
    await session.refresh(tx)
    return tx


async def update_transaction(
    session: AsyncSession,
    user: User,
    transaction_id: int,
    data: TransactionUpdate,
) -> Transaction:
    tx = await _get_own(session, user, transaction_id)
    changes = data.model_dump(exclude_none=True)
    if "category_id" in changes:
        tx.category = await get_available_category(
            session, user, changes.pop("category_id")
        )
    for field, value in changes.items():
        setattr(tx, field, value)
    await session.commit()
    await session.refresh(tx)
    return tx


async def delete_transaction(
    session: AsyncSession, user: User, transaction_id: int
) -> None:
    tx = await _get_own(session, user, transaction_id)
    await session.delete(tx)
    await session.commit()
