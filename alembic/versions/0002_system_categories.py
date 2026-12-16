"""Системные категории доходов и расходов.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

EXPENSES = [
    "Продукты",
    "Транспорт",
    "Жильё и ЖКХ",
    "Кафе и рестораны",
    "Здоровье",
    "Развлечения",
    "Одежда",
    "Связь и интернет",
    "Подписки",
    "Прочие расходы",
]
INCOMES = [
    "Зарплата",
    "Подработка",
    "Подарки",
    "Проценты и кешбэк",
    "Прочие доходы",
]

categories = sa.table(
    "categories",
    sa.column("name", sa.String),
    sa.column("kind", sa.String),
    sa.column("user_id", sa.Integer),
)


def upgrade() -> None:
    rows = [{"name": n, "kind": "expense", "user_id": None} for n in EXPENSES]
    rows += [{"name": n, "kind": "income", "user_id": None} for n in INCOMES]
    op.bulk_insert(categories, rows)


def downgrade() -> None:
    op.execute("delete from categories where user_id is null")
