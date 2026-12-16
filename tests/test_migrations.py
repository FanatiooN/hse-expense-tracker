import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.session import session_maker


async def test_system_categories_seeded():
    async with session_maker() as s:
        rows = (
            await s.execute(
                text(
                    "select kind, count(*) from categories "
                    "where user_id is null group by kind"
                )
            )
        ).all()
    assert dict(rows) == {"expense": 10, "income": 5}


async def _create_user(s) -> int:
    return (
        await s.execute(
            text(
                "insert into users "
                "(first_name, last_name, login, password_hash) "
                "values ('a', 'b', 'tester', 'x') returning id"
            )
        )
    ).scalar_one()


async def test_transaction_amount_must_be_positive():
    async with session_maker() as s:
        user_id = await _create_user(s)
        cat_id = (
            await s.execute(
                text("select id from categories where name = 'Продукты'")
            )
        ).scalar_one()
        await s.commit()
        with pytest.raises(IntegrityError):
            await s.execute(
                text(
                    "insert into transactions "
                    "(user_id, category_id, title, amount, date) "
                    "values (:u, :c, 'x', 0, current_date)"
                ),
                {"u": user_id, "c": cat_id},
            )


async def test_category_kind_is_checked():
    async with session_maker() as s:
        with pytest.raises(IntegrityError):
            await s.execute(
                text("insert into categories (name, kind) values ('x', 'bad')")
            )


async def test_system_category_names_are_unique():
    async with session_maker() as s:
        with pytest.raises(IntegrityError):
            await s.execute(
                text(
                    "insert into categories (name, kind) "
                    "values ('Продукты', 'expense')"
                )
            )
