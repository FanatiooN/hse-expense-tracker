"""Категории: системные — всем, пользовательские — владельцу."""

from sqlalchemy import exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.models import (
    Category,
    CategoryKind,
    RegularPayment,
    Transaction,
    User,
)
from app.schemas.category import CategoryCreate, CategoryUpdate


def _available(user: User):
    """Условие «категория видна пользователю»."""
    return or_(Category.user_id.is_(None), Category.user_id == user.id)


async def list_categories(
    session: AsyncSession, user: User, kind: CategoryKind | None
) -> list[Category]:
    query = select(Category).where(_available(user))
    if kind is not None:
        query = query.where(Category.kind == kind)
    # системные идут первыми
    query = query.order_by(Category.user_id.is_not(None), Category.name)
    return list(await session.scalars(query))


async def get_available_category(
    session: AsyncSession, user: User, category_id: int
) -> Category:
    """Системная или своя категория — её можно указать в записи."""
    category = await session.scalar(
        select(Category).where(Category.id == category_id, _available(user))
    )
    if category is None:
        raise NotFoundError("Category not found")
    return category


async def get_own_category(
    session: AsyncSession, user: User, category_id: int
) -> Category:
    """Категория, которую пользователь может менять."""
    category = await get_available_category(session, user, category_id)
    if category.is_system:
        raise ForbiddenError("System categories cannot be changed")
    return category


async def _commit_or_conflict(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("Category already exists") from exc


async def _check_name_free(
    session: AsyncSession,
    user: User,
    name: str,
    kind: CategoryKind,
    exclude_id: int | None = None,
) -> None:
    """Проверяет, что имя категории ещё не занято.

    Имя не должно повторять системную или другую свою категорию того
    же типа. Иначе в списках появятся две одинаковые «Продукты», и их не
    отличить. Регистр не учитываем: «продукты» и «Продукты» для человека
    одно и то же.
    """
    query = select(Category.id).where(
        _available(user),
        Category.kind == kind,
        func.lower(Category.name) == name.lower(),
    )
    if exclude_id is not None:
        query = query.where(Category.id != exclude_id)
    if await session.scalar(query.limit(1)) is not None:
        raise ConflictError("Category already exists")


async def create_category(
    session: AsyncSession, user: User, data: CategoryCreate
) -> Category:
    await _check_name_free(session, user, data.name, data.kind)
    category = Category(name=data.name, kind=data.kind, user_id=user.id)
    session.add(category)
    await _commit_or_conflict(session)
    return category


async def update_category(
    session: AsyncSession, user: User, category_id: int, data: CategoryUpdate
) -> Category:
    category = await get_own_category(session, user, category_id)
    await _check_name_free(
        session, user, data.name, category.kind, exclude_id=category.id
    )
    category.name = data.name
    await _commit_or_conflict(session)
    return category


async def delete_category(
    session: AsyncSession, user: User, category_id: int
) -> None:
    """Удаляет свою категорию, если на неё ничего не ссылается."""
    category = await get_own_category(session, user, category_id)
    in_use = await session.scalar(
        select(
            exists().where(Transaction.category_id == category.id)
            | exists().where(RegularPayment.category_id == category.id)
        )
    )
    if in_use:
        raise ConflictError("Category is in use")
    await session.delete(category)
    await session.commit()
