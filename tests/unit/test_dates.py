import datetime as dt

import pytest

from app.models import PaymentPeriod
from app.services.reminders import next_occurrence, remind_at


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (dt.date(2026, 1, 31), dt.date(2026, 2, 28)),
        (dt.date(2028, 1, 31), dt.date(2028, 2, 29)),
        (dt.date(2026, 12, 15), dt.date(2027, 1, 15)),
        (dt.date(2026, 3, 10), dt.date(2026, 4, 10)),
    ],
)
def test_monthly(day, expected):
    assert next_occurrence(day, PaymentPeriod.MONTHLY) == expected


def test_weekly():
    assert next_occurrence(
        dt.date(2026, 12, 28), PaymentPeriod.WEEKLY
    ) == dt.date(2027, 1, 4)


def test_remind_at_day_before():
    assert remind_at(dt.date(2026, 3, 10), 9) == dt.datetime(
        2026, 3, 9, 9, tzinfo=dt.UTC
    )
    assert remind_at(dt.date(2026, 1, 1), 0) == dt.datetime(
        2025, 12, 31, tzinfo=dt.UTC
    )
