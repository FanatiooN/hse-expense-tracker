"""Финансовые рекомендации по правилам.

Чистые функции без обращения к БД: на вход — агрегаты за текущий
и прошлый месяц, на выход — список рекомендаций.
"""

from dataclasses import dataclass, field
from decimal import Decimal

GROWTH_THRESHOLD = Decimal("0.30")  # рост категории больше чем на 30%
GROWTH_MIN_AMOUNT = Decimal("1000")  # мелкие категории не трогаем
LOW_SAVINGS = 10.0
GOOD_SAVINGS = 20.0
NEEDS_LIMIT = Decimal("0.50")
WANTS_LIMIT = Decimal("0.30")
REGULAR_LIMIT = Decimal("0.25")

# категории для правила 50/30/20
NEEDS = {
    "Жильё и ЖКХ",
    "Продукты",
    "Транспорт",
    "Здоровье",
    "Связь и интернет",
}
WANTS = {"Кафе и рестораны", "Развлечения", "Одежда", "Подписки"}


@dataclass(frozen=True)
class Recommendation:
    code: str
    severity: str  # info | warning | critical
    title: str
    message: str


@dataclass
class FinanceSnapshot:
    """Агрегаты за текущий месяц (и прошлый — для сравнения)."""

    income: Decimal
    expense: Decimal
    transactions_count: int
    expense_by_category: dict[str, Decimal] = field(default_factory=dict)
    prev_expense_by_category: dict[str, Decimal] = field(default_factory=dict)
    # траты больше трёх медианных за 90 дней
    large_expenses: list[Decimal] = field(default_factory=list)
    # регулярные платежи в пересчёте на месяц
    monthly_regular_total: Decimal = Decimal("0")

    @property
    def savings_rate(self) -> float | None:
        if self.income <= 0:
            return None
        return float((self.income - self.expense) / self.income * 100)


def _money(value: Decimal) -> str:
    """Сумма как в интерфейсе: 6 689,19 (неразрывный пробел)."""
    return f"{value:,.2f}".replace(",", "\u00a0").replace(".", ",")


def _rate(value: float, digits: int = 1) -> str:
    """Процент как в интерфейсе: 69,9 % (неразрывный пробел)."""
    return f"{value:.{digits}f}".replace(".", ",") + "\u00a0%"


def _savings(s: FinanceSnapshot) -> list[Recommendation]:
    if s.expense > s.income:
        return [
            Recommendation(
                "overspending",
                "critical",
                "Расходы превышают доходы",
                f"В этом месяце расходы ({_money(s.expense)}) больше доходов "
                f"({_money(s.income)}). Пересмотрите необязательные траты.",
            )
        ]
    rate = s.savings_rate
    if rate is None:
        return []
    if rate < LOW_SAVINGS:
        return [
            Recommendation(
                "low_savings",
                "warning",
                "Низкая норма сбережений",
                f"Вы откладываете {_rate(rate)} дохода. "
                "Постарайтесь сохранять хотя бы 10–20\u00a0%.",
            )
        ]
    if rate >= GOOD_SAVINGS:
        return [
            Recommendation(
                "good_savings",
                "info",
                "Хорошая норма сбережений",
                f"Вы откладываете {_rate(rate)} дохода — так держать.",
            )
        ]
    return []


def _category_growth(s: FinanceSnapshot) -> list[Recommendation]:
    result = []
    for name, current in sorted(s.expense_by_category.items()):
        previous = s.prev_expense_by_category.get(name, Decimal("0"))
        if previous <= 0 or current <= GROWTH_MIN_AMOUNT:
            continue
        growth = (current - previous) / previous
        if growth > GROWTH_THRESHOLD:
            rate = _rate(growth * 100, 0)
            change = f"{_money(previous)} → {_money(current)}"
            result.append(
                Recommendation(
                    "category_growth",
                    "warning",
                    f"Рост расходов: {name}",
                    f"Расходы в категории «{name}» выросли на {rate} "
                    f"к прошлому месяцу ({change}).",
                )
            )
    return result


def _large_expenses(s: FinanceSnapshot) -> list[Recommendation]:
    if not s.large_expenses:
        return []
    count = len(s.large_expenses)
    biggest = _money(max(s.large_expenses))
    return [
        Recommendation(
            "large_expense",
            "info",
            "Крупные траты",
            f"Крупных трат в этом месяце: {count}, самая большая — {biggest}. "
            "Проверьте, были ли они запланированы.",
        )
    ]


def _budget_rule(s: FinanceSnapshot) -> list[Recommendation]:
    """Правило 50/30/20: обязательные ≤ 50% дохода, желания ≤ 30%."""
    if s.income <= 0:
        return []
    needs = sum(
        (v for k, v in s.expense_by_category.items() if k in NEEDS),
        Decimal("0"),
    )
    wants = sum(
        (v for k, v in s.expense_by_category.items() if k in WANTS),
        Decimal("0"),
    )
    result = []
    if needs / s.income > NEEDS_LIMIT:
        result.append(
            Recommendation(
                "needs_over_50",
                "warning",
                "Много обязательных расходов",
                f"Обязательные расходы занимают "
                f"{_rate(needs / s.income * 100, 0)} дохода "
                "(рекомендуется не больше 50\u00a0%).",
            )
        )
    if wants / s.income > WANTS_LIMIT:
        result.append(
            Recommendation(
                "wants_over_30",
                "warning",
                "Много трат на желания",
                "Кафе, развлечения, одежда и подписки — "
                f"{_rate(wants / s.income * 100, 0)} дохода "
                "(рекомендуется не больше 30\u00a0%).",
            )
        )
    return result


def _regular_payments(s: FinanceSnapshot) -> list[Recommendation]:
    if s.income <= 0 or s.monthly_regular_total / s.income <= REGULAR_LIMIT:
        return []
    share = s.monthly_regular_total / s.income * 100
    return [
        Recommendation(
            "regular_payments_high",
            "warning",
            "Высокая доля регулярных платежей",
            f"Регулярные платежи — около {_rate(share, 0)} дохода. "
            "Проверьте, от каких подписок можно отказаться.",
        )
    ]


def evaluate(snapshot: FinanceSnapshot) -> list[Recommendation]:
    """Применяет все правила к агрегатам."""
    if snapshot.transactions_count == 0:
        return [
            Recommendation(
                "no_data",
                "info",
                "Нет данных",
                "За этот месяц нет транзакций. Добавляйте доходы и расходы, "
                "чтобы получать персональные советы.",
            )
        ]
    return [
        *_savings(snapshot),
        *_category_growth(snapshot),
        *_large_expenses(snapshot),
        *_budget_rule(snapshot),
        *_regular_payments(snapshot),
    ]
