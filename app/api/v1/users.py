"""Профиль текущего пользователя."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.schemas.user import UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
async def get_me(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserRead)
async def update_me(data: UserUpdate, user: CurrentUser, session: SessionDep):
    """Изменение имени и фамилии."""
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    await session.commit()
    return user
