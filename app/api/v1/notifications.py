"""Уведомления о предстоящих регулярных платежах."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, SessionDep
from app.schemas.common import Page, PageParams, PathId, page_params
from app.schemas.notification import NotificationRead, ReadAllResult
from app.services import notifications

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=Page[NotificationRead])
async def list_notifications(
    user: CurrentUser,
    session: SessionDep,
    page: Annotated[PageParams, Depends(page_params)],
    is_read: bool | None = None,
):
    """Уведомления, новые первыми; is_read=false — непрочитанные."""
    items, total = await notifications.list_notifications(
        session, user, is_read, page
    )
    return Page(items=items, total=total, page=page.page, size=page.size)


@router.post("/read-all", response_model=ReadAllResult)
async def read_all(user: CurrentUser, session: SessionDep):
    """Отметить все уведомления прочитанными."""
    return ReadAllResult(
        updated=await notifications.mark_all_read(session, user)
    )


@router.post("/{notification_id}/read", response_model=NotificationRead)
async def read_one(
    notification_id: PathId, user: CurrentUser, session: SessionDep
):
    return await notifications.mark_read(session, user, notification_id)
