"""Категории доходов и расходов."""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.models import CategoryKind
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.schemas.common import PathId
from app.services import categories

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryRead])
async def list_categories(
    user: CurrentUser, session: SessionDep, kind: CategoryKind | None = None
):
    """Системные и собственные категории пользователя."""
    return await categories.list_categories(session, user, kind)


@router.post(
    "", response_model=CategoryRead, status_code=status.HTTP_201_CREATED
)
async def create_category(
    data: CategoryCreate, user: CurrentUser, session: SessionDep
):
    return await categories.create_category(session, user, data)


@router.patch("/{category_id}", response_model=CategoryRead)
async def update_category(
    category_id: PathId,
    data: CategoryUpdate,
    user: CurrentUser,
    session: SessionDep,
):
    return await categories.update_category(session, user, category_id, data)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: PathId, user: CurrentUser, session: SessionDep
) -> None:
    """Удаление своей категории; используемую удалить нельзя."""
    await categories.delete_category(session, user, category_id)
