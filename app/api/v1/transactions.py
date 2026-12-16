"""Транзакции: CRUD, фильтры, сортировка, пагинация и экспорт."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.common import Page, PageParams, PathId, page_params
from app.schemas.transaction import (
    TransactionCreate,
    TransactionFilters,
    TransactionRead,
    TransactionUpdate,
)
from app.services import export, transactions

router = APIRouter(prefix="/transactions", tags=["transactions"])

Filters = Annotated[TransactionFilters, Query()]

EXPORT_TYPES = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ),
}


@router.get("", response_model=Page[TransactionRead])
async def list_transactions(
    user: CurrentUser,
    session: SessionDep,
    filters: Filters,
    page: Annotated[PageParams, Depends(page_params)],
):
    """Личные транзакции или, с group_id, общие транзакции группы."""
    items, total = await transactions.list_transactions(
        session, user, filters, page
    )
    return Page(items=items, total=total, page=page.page, size=page.size)


@router.get("/export", response_class=Response)
async def export_transactions(
    user: CurrentUser,
    session: SessionDep,
    filters: Filters,
    file_format: Annotated[
        Literal["csv", "xlsx"], Query(alias="format")
    ] = "csv",
):
    """Выгрузка транзакций по тем же фильтрам в CSV или XLSX."""
    rows = await transactions.export_transactions(session, user, filters)
    content = (
        export.to_csv(rows) if file_format == "csv" else export.to_xlsx(rows)
    )
    filename = f"transactions.{file_format}"
    return Response(
        content,
        media_type=EXPORT_TYPES[file_format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "", response_model=TransactionRead, status_code=status.HTTP_201_CREATED
)
async def create_transaction(
    data: TransactionCreate, user: CurrentUser, session: SessionDep
):
    """Доход или расход; с group_id — общая запись группы."""
    return await transactions.create_transaction(session, user, data)


@router.get("/{transaction_id}", response_model=TransactionRead)
async def get_transaction(
    transaction_id: PathId, user: CurrentUser, session: SessionDep
):
    return await transactions.get_transaction(session, user, transaction_id)


@router.patch("/{transaction_id}", response_model=TransactionRead)
async def update_transaction(
    transaction_id: PathId,
    data: TransactionUpdate,
    user: CurrentUser,
    session: SessionDep,
):
    return await transactions.update_transaction(
        session, user, transaction_id, data
    )


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    transaction_id: PathId, user: CurrentUser, session: SessionDep
) -> None:
    await transactions.delete_transaction(session, user, transaction_id)
