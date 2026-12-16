from decimal import Decimal

from app.services.advice.rules import FinanceSnapshot, evaluate

D = Decimal


def codes(snapshot: FinanceSnapshot) -> list[str]:
    return [r.code for r in evaluate(snapshot)]


def snap(income="100000", expense="85000", count=10, **kw) -> FinanceSnapshot:
    return FinanceSnapshot(
        income=D(income), expense=D(expense), transactions_count=count, **kw
    )


def test_no_data_excludes_other_rules():
    assert codes(snap(income="0", expense="0", count=0)) == ["no_data"]


def test_overspending():
    rec = evaluate(snap(expense="120000"))[0]
    assert (rec.code, rec.severity) == ("overspending", "critical")


def test_overspending_without_income():
    assert codes(snap(income="0", expense="10")) == ["overspending"]


def test_savings_thresholds():
    assert codes(snap(expense="95000")) == ["low_savings"]  # 5%
    assert codes(snap(expense="90000")) == []  # ровно 10% — не низкая
    assert codes(snap(expense="85000")) == []  # 15%
    assert codes(snap(expense="80000")) == ["good_savings"]  # ровно 20%


def test_category_growth_threshold():
    base = {"prev_expense_by_category": {"Кафе и рестораны": D("2000")}}
    exactly_30 = snap(
        expense_by_category={"Кафе и рестораны": D("2600")}, **base
    )
    above_30 = snap(
        expense_by_category={"Кафе и рестораны": D("2600.20")}, **base
    )
    assert "category_growth" not in codes(exactly_30)
    assert "category_growth" in codes(above_30)


def test_category_growth_ignores_small_and_new_categories():
    small = snap(
        expense_by_category={"Подписки": D("1000")},
        prev_expense_by_category={"Подписки": D("100")},
    )
    new = snap(expense_by_category={"Одежда": D("5000")})
    assert "category_growth" not in codes(small)
    assert "category_growth" not in codes(new)


def test_large_expense():
    recs = evaluate(snap(large_expenses=[D("30000"), D("45000")]))
    rec = next(r for r in recs if r.code == "large_expense")
    # суммы в тексте — как в интерфейсе: разряды через неразрывный
    # пробел, запятая
    assert "2" in rec.message and "45\u00a0000,00" in rec.message


def test_messages_use_russian_number_format():
    overspending = evaluate(snap(income="1234.5", expense="2000"))[0]
    assert (
        "2\u00a0000,00" in overspending.message
        and "1\u00a0234,50" in overspending.message
    )
    good = next(
        r for r in evaluate(snap(expense="30100")) if r.code == "good_savings"
    )
    assert "69,9\u00a0%" in good.message


def test_budget_rule():
    needs = snap(
        expense_by_category={"Жильё и ЖКХ": D("40000"), "Продукты": D("10001")}
    )
    wants = snap(
        expense_by_category={
            "Кафе и рестораны": D("20000"),
            "Подписки": D("10001"),
        }
    )
    on_limit = snap(
        expense_by_category={"Жильё и ЖКХ": D("50000"), "Одежда": D("30000")}
    )
    assert "needs_over_50" in codes(needs)
    assert "wants_over_30" in codes(wants)
    assert not {"needs_over_50", "wants_over_30"} & set(codes(on_limit))


def test_regular_payments_share():
    assert "regular_payments_high" in codes(
        snap(monthly_regular_total=D("25001"))
    )
    assert "regular_payments_high" not in codes(
        snap(monthly_regular_total=D("25000"))
    )


def test_income_dependent_rules_skip_without_income():
    s = snap(
        income="0",
        expense="0",
        count=3,
        expense_by_category={"Жильё и ЖКХ": D("1")},
        monthly_regular_total=D("1000"),
    )
    assert codes(s) == []
