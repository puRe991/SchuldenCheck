from decimal import Decimal

from schuldencheck.calculator import Debt, RepaymentStrategy, calculate_plan, compare_strategies, format_eur


def sample_debts():
    return [
        Debt("A", "1000", "20", "50", 2),
        Debt("B", "500", "5", "25", 1),
    ]


def test_calculates_feasible_repayment_plan():
    plan = calculate_plan(sample_debts(), "250", strategy=RepaymentStrategy.AVALANCHE, start_year=2026, start_month=1)

    assert plan.feasible is True
    assert plan.payoff_months > 0
    assert plan.schedule[-1].remaining_balance == Decimal("0.00")
    assert plan.total_interest > Decimal("0")
    assert plan.debt_free_label is not None


def test_detects_budget_below_minimum_payments():
    plan = calculate_plan(sample_debts(), "40", strategy=RepaymentStrategy.SNOWBALL)

    assert plan.feasible is False
    assert "Mindestzahlungen" in plan.warning


def test_strategy_comparison_includes_all_strategies():
    plans = compare_strategies(sample_debts(), "250", start_year=2026, start_month=1)

    assert [plan.strategy for plan in plans] == list(RepaymentStrategy)
    assert all(plan.feasible for plan in plans)


def test_custom_strategy_uses_priority_for_extra_payment():
    plan = calculate_plan(sample_debts(), "250", strategy=RepaymentStrategy.CUSTOM, start_year=2026, start_month=1)

    first_month_payment_names = [payment.debt_name for payment in plan.schedule[0].payments]
    assert first_month_payment_names[0] == "B"


def test_formats_euro_in_german_style():
    assert format_eur("1234.5") == "1.234,50 €"
