"""Группы для учёта общих (например, семейных) расходов."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.analytics import GroupAnalytics, PeriodQuery
from app.schemas.common import PathId
from app.schemas.group import GroupCreate, GroupRead, GroupUpdate, MemberAdd
from app.services import analytics, groups

router = APIRouter(prefix="/groups", tags=["groups"])


@router.post("", response_model=GroupRead, status_code=status.HTTP_201_CREATED)
async def create_group(
    data: GroupCreate, user: CurrentUser, session: SessionDep
):
    """Создание группы; создатель становится её владельцем."""
    return GroupRead.from_group(await groups.create_group(session, user, data))


@router.get("", response_model=list[GroupRead])
async def list_groups(user: CurrentUser, session: SessionDep):
    """Группы, в которых состоит пользователь."""
    return [
        GroupRead.from_group(g)
        for g in await groups.list_groups(session, user)
    ]


@router.get("/{group_id}", response_model=GroupRead)
async def get_group(group_id: PathId, user: CurrentUser, session: SessionDep):
    return GroupRead.from_group(
        await groups.get_group_for_member(session, user, group_id)
    )


@router.patch("/{group_id}", response_model=GroupRead)
async def update_group(
    group_id: PathId, data: GroupUpdate, user: CurrentUser, session: SessionDep
):
    return GroupRead.from_group(
        await groups.update_group(session, user, group_id, data)
    )


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_group(
    group_id: PathId, user: CurrentUser, session: SessionDep
) -> None:
    await groups.delete_group(session, user, group_id)


@router.post(
    "/{group_id}/members",
    response_model=GroupRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_member(
    group_id: PathId, data: MemberAdd, user: CurrentUser, session: SessionDep
):
    """Добавление участника по логину (только владелец)."""
    return GroupRead.from_group(
        await groups.add_member(session, user, group_id, data.login)
    )


@router.delete(
    "/{group_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def remove_member(
    group_id: PathId, user_id: PathId, user: CurrentUser, session: SessionDep
) -> None:
    """Исключение участника владельцем или выход из группы."""
    await groups.remove_member(session, user, group_id, user_id)


@router.get("/{group_id}/analytics", response_model=GroupAnalytics)
async def group_analytics(
    group_id: PathId,
    user: CurrentUser,
    session: SessionDep,
    dates: Annotated[PeriodQuery, Query()],
):
    """Аналитика группы: по категориям, участникам и месяцам."""
    date_from, date_to = analytics.resolve_period(
        dates.date_from, dates.date_to
    )
    return await analytics.group_analytics(
        session, user, group_id, date_from, date_to
    )
