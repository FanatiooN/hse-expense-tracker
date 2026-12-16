"""Группы пользователей и управление участниками.

Не участник группы получает 404 (группа для него «не существует»),
участник без прав owner — 403.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.models import Group, GroupMember, GroupRole, User
from app.schemas.group import GroupCreate, GroupUpdate


async def get_membership(
    session: AsyncSession, group_id: int, user_id: int
) -> GroupMember | None:
    return await session.get(GroupMember, (group_id, user_id))


async def _load_group(session: AsyncSession, group_id: int) -> Group | None:
    return await session.scalar(
        select(Group)
        .where(Group.id == group_id)
        .options(selectinload(Group.members))
        .execution_options(populate_existing=True)
    )


async def get_group_for_member(
    session: AsyncSession, user: User, group_id: int
) -> Group:
    """Группа, в которой состоит пользователь."""
    if await get_membership(session, group_id, user.id) is None:
        raise NotFoundError("Group not found")
    return await _load_group(session, group_id)


async def get_group_for_owner(
    session: AsyncSession, user: User, group_id: int
) -> Group:
    """Группа, которой пользователь владеет."""
    membership = await get_membership(session, group_id, user.id)
    if membership is None:
        raise NotFoundError("Group not found")
    if membership.role != GroupRole.OWNER:
        raise ForbiddenError("Only the group owner can do this")
    return await _load_group(session, group_id)


async def create_group(
    session: AsyncSession, user: User, data: GroupCreate
) -> Group:
    group = Group(name=data.name)
    group.members.append(GroupMember(user_id=user.id, role=GroupRole.OWNER))
    session.add(group)
    await session.commit()
    return await _load_group(session, group.id)


async def list_groups(session: AsyncSession, user: User) -> list[Group]:
    query = (
        select(Group)
        .join(GroupMember)
        .where(GroupMember.user_id == user.id)
        .options(selectinload(Group.members))
        .order_by(Group.id)
    )
    return list(await session.scalars(query))


async def update_group(
    session: AsyncSession, user: User, group_id: int, data: GroupUpdate
) -> Group:
    group = await get_group_for_owner(session, user, group_id)
    group.name = data.name
    await session.commit()
    return await _load_group(session, group_id)


async def delete_group(
    session: AsyncSession, user: User, group_id: int
) -> None:
    """Удаляет группу вместе с членством и общими транзакциями."""
    group = await get_group_for_owner(session, user, group_id)
    await session.delete(group)
    await session.commit()


async def add_member(
    session: AsyncSession, user: User, group_id: int, login: str
) -> Group:
    await get_group_for_owner(session, user, group_id)
    new_user = await session.scalar(select(User).where(User.login == login))
    if new_user is None:
        raise NotFoundError("User not found")
    if await get_membership(session, group_id, new_user.id) is not None:
        raise ConflictError("User is already a member")
    session.add(
        GroupMember(
            group_id=group_id, user_id=new_user.id, role=GroupRole.MEMBER
        )
    )
    await session.commit()
    return await _load_group(session, group_id)


async def remove_member(
    session: AsyncSession, user: User, group_id: int, member_id: int
) -> None:
    """Owner исключает участника, участник выходит сам, owner — нет."""
    own = await get_membership(session, group_id, user.id)
    if own is None:
        raise NotFoundError("Group not found")
    if member_id == user.id:
        if own.role == GroupRole.OWNER:
            raise ConflictError(
                "Owner cannot leave the group, delete it instead"
            )
        target = own
    else:
        if own.role != GroupRole.OWNER:
            raise ForbiddenError("Only the group owner can do this")
        target = await get_membership(session, group_id, member_id)
        if target is None:
            raise NotFoundError("Member not found")
    await session.delete(target)
    await session.commit()
