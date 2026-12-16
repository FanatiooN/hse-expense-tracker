"""Выгрузка транзакций в CSV и XLSX."""

import csv
import io

from openpyxl import Workbook

from app.models import Transaction

HEADERS = ["date", "title", "kind", "category", "amount"]


def _rows(transactions: list[Transaction]) -> list[list]:
    return [
        [
            tx.date.isoformat(),
            tx.title,
            str(tx.kind),
            tx.category.name,
            tx.amount,
        ]
        for tx in transactions
    ]


def to_csv(transactions: list[Transaction]) -> bytes:
    """CSV в UTF-8 с BOM — так Excel правильно открывает кириллицу."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADERS)
    writer.writerows(_rows(transactions))
    return buffer.getvalue().encode("utf-8-sig")


def to_xlsx(transactions: list[Transaction]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Transactions"
    sheet.append(HEADERS)
    for row in _rows(transactions):
        row[-1] = float(row[-1])  # в Excel сумма должна быть числом
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
