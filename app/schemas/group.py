"""Схемы групп."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.enums import GroupRole

GroupName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
]


class GroupCreate(BaseModel):
    name: GroupName


class GroupUpdate(BaseModel):
    name: GroupName


class MemberAdd(BaseModel):
    login: str


class MemberRead(BaseModel):
    user_id: int
    login: str
    first_name: str
    last_name: str
    role: GroupRole
    joined_at: datetime


class GroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime
    members: list[MemberRead]

    @classmethod
    def from_group(cls, group) -> "GroupRead":
        """Собирает ответ из группы с загруженными участниками."""
        members = [
            MemberRead(
                user_id=m.user_id,
                login=m.user.login,
                first_name=m.user.first_name,
                last_name=m.user.last_name,
                role=m.role,
                joined_at=m.joined_at,
            )
            for m in group.members
        ]
        return cls(
            id=group.id,
            name=group.name,
            created_at=group.created_at,
            members=members,
        )
