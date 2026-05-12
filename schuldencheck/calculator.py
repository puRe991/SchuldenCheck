"""Core repayment calculations for SchuldenCheck.

The module intentionally has no third-party dependencies so it can be used from
scripts, desktop wrappers, cron jobs or the bundled command line interface.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, getcontext
from enum import StrEnum
from typing import Iterable

getcontext().prec = 28
CENT = Decimal("0.01")
ZERO = Decimal("0")


class RepaymentStrategy(StrEnum):
    """Supported strategies for distributing money above minimum payments."""

    AVALANCHE = "avalanche"
    SNOWBALL = "snowball"
    CUSTOM = "custom"

    @property
    def label(self) -> str:
        return {
            RepaymentStrategy.AVALANCHE: "Zinslawine",
            RepaymentStrategy.SNOWBALL: "Schneeball",
            RepaymentStrategy.CUSTOM: "Eigene Reihenfolge",
        }[self]


@dataclass(frozen=True)
class Debt:
    """A single liability that should be repaid."""

    name: str
    balance: Decimal | int | float | str
    apr: Decimal | int | float | str
    minimum_payment: Decimal | int | float | str
    priority: int = 1

    def normalized(self) -> "Debt":
        return Debt(
            name=self.name.strip() or "Unbenannte Schuld",
            balance=max_money(self.balance),
            apr=max_money(self.apr),
            minimum_payment=max_money(self.minimum_payment),
            priority=max(1, int(self.priority)),
        )


@dataclass(frozen=True)
class Payment:
    debt_name: str
    amount: Decimal
    is_extra: bool = False


@dataclass(frozen=True)
class MonthlyRow:
    month: int
    label: str
    payments: tuple[Payment, ...]
    interest: Decimal
    principal: Decimal
    remaining_balance: Decimal
    unused_budget: Decimal


@dataclass(frozen=True)
class DebtResult:
    name: str
    paid_off_month: int | None
    paid_off_label: str | None


@dataclass(frozen=True)
class RepaymentPlan:
    strategy: RepaymentStrategy
    feasible: bool
    minimum_required: Decimal
    monthly_available: Decimal
    starting_balance: Decimal
    total_interest: Decimal
    total_paid: Decimal
    payoff_months: int
    debt_free_label: str | None
    schedule: tuple[MonthlyRow, ...] = field(default_factory=tuple)
    debts: tuple[DebtResult, ...] = field(default_factory=tuple)
    warning: str | None = None

    @property
    def saved_interest_vs(self) -> Decimal:
        """Placeholder-friendly value for reports; comparisons compute savings."""
        return ZERO


def calculate_plan(
    debts: Iterable[Debt],
    monthly_budget: Decimal | int | float | str,
    *,
    extra_payment: Decimal | int | float | str = ZERO,
    strategy: RepaymentStrategy | str = RepaymentStrategy.AVALANCHE,
    start_year: int | None = None,
    start_month: int | None = None,
    max_months: int = 600,
) -> RepaymentPlan:
    """Calculate a month-by-month debt repayment plan.

    Interest is compounded monthly using ``apr / 12``. Minimum payments are paid
    first; all remaining budget is then directed according to the selected
    strategy.
    """

    normalized_debts = tuple(debt.normalized() for debt in debts if debt.normalized().balance > ZERO)
    strategy = RepaymentStrategy(strategy)
    monthly_available = money(monthly_budget) + money(extra_payment)
    minimum_required = sum((min(debt.balance, debt.minimum_payment) for debt in normalized_debts), ZERO)
    starting_balance = sum((debt.balance for debt in normalized_debts), ZERO)
    start = date(start_year or date.today().year, start_month or date.today().month, 1)

    if not normalized_debts:
        return RepaymentPlan(
            strategy=strategy,
            feasible=True,
            minimum_required=ZERO,
            monthly_available=monthly_available,
            starting_balance=ZERO,
            total_interest=ZERO,
            total_paid=ZERO,
            payoff_months=0,
            debt_free_label=None,
        )

    if monthly_available <= ZERO or monthly_available < minimum_required:
        return RepaymentPlan(
            strategy=strategy,
            feasible=False,
            minimum_required=minimum_required,
            monthly_available=monthly_available,
            starting_balance=starting_balance,
            total_interest=ZERO,
            total_paid=ZERO,
            payoff_months=0,
            debt_free_label=None,
            debts=tuple(DebtResult(debt.name, None, None) for debt in normalized_debts),
            warning=(
                "Das monatliche Budget deckt die Mindestzahlungen nicht: "
                f"{format_eur(monthly_available)} verfügbar, {format_eur(minimum_required)} nötig."
            ),
        )

    states = [
        {
            "name": debt.name,
            "balance": debt.balance,
            "apr": debt.apr,
            "minimum_payment": debt.minimum_payment,
            "priority": debt.priority,
            "paid_off_month": None,
            "paid_off_label": None,
        }
        for debt in normalized_debts
    ]
    schedule: list[MonthlyRow] = []
    total_interest = ZERO

    for month_index in range(max_months):
        if all(state["balance"] <= ZERO for state in states):
            break

        payments: list[Payment] = []
        budget_left = monthly_available
        month_interest = ZERO

        for state in active_states(states):
            interest = quantize_money(state["balance"] * (state["apr"] / Decimal("100") / Decimal("12")))
            state["balance"] += interest
            month_interest += interest

        for state in active_states(states):
            payment = min(state["balance"], state["minimum_payment"], budget_left)
            if payment <= ZERO:
                continue
            state["balance"] = quantize_money(state["balance"] - payment)
            budget_left = quantize_money(budget_left - payment)
            payments.append(Payment(str(state["name"]), payment, False))

        for state in order_states(active_states(states), strategy):
            if budget_left <= ZERO:
                break
            payment = min(state["balance"], budget_left)
            if payment <= ZERO:
                continue
            state["balance"] = quantize_money(state["balance"] - payment)
            budget_left = quantize_money(budget_left - payment)
            payments.append(Payment(str(state["name"]), payment, True))

        label = month_label(start, month_index)
        for state in states:
            if state["balance"] <= ZERO and state["paid_off_month"] is None:
                state["balance"] = ZERO
                state["paid_off_month"] = month_index + 1
                state["paid_off_label"] = label

        paid_this_month = sum((payment.amount for payment in payments), ZERO)
        principal = max(ZERO, paid_this_month - month_interest)
        remaining = sum((state["balance"] for state in states), ZERO)
        total_interest += month_interest

        schedule.append(
            MonthlyRow(
                month=month_index + 1,
                label=label,
                payments=tuple(merge_payments(payments)),
                interest=quantize_money(month_interest),
                principal=quantize_money(principal),
                remaining_balance=quantize_money(remaining),
                unused_budget=quantize_money(budget_left),
            )
        )

    feasible = all(state["balance"] <= ZERO for state in states)
    total_interest = quantize_money(total_interest)
    return RepaymentPlan(
        strategy=strategy,
        feasible=feasible,
        minimum_required=minimum_required,
        monthly_available=monthly_available,
        starting_balance=starting_balance,
        total_interest=total_interest,
        total_paid=quantize_money(starting_balance + total_interest),
        payoff_months=len(schedule) if feasible else max_months,
        debt_free_label=schedule[-1].label if feasible and schedule else None,
        schedule=tuple(schedule),
        debts=tuple(
            DebtResult(str(state["name"]), state["paid_off_month"], state["paid_off_label"])
            for state in states
        ),
        warning=None if feasible else "Der Plan konnte innerhalb der maximalen Laufzeit nicht abgeschlossen werden.",
    )


def compare_strategies(
    debts: Iterable[Debt],
    monthly_budget: Decimal | int | float | str,
    *,
    extra_payment: Decimal | int | float | str = ZERO,
    start_year: int | None = None,
    start_month: int | None = None,
) -> tuple[RepaymentPlan, ...]:
    debt_tuple = tuple(debts)
    return tuple(
        calculate_plan(
            debt_tuple,
            monthly_budget,
            extra_payment=extra_payment,
            strategy=strategy,
            start_year=start_year,
            start_month=start_month,
        )
        for strategy in RepaymentStrategy
    )


def active_states(states: list[dict[str, object]]) -> list[dict[str, object]]:
    return [state for state in states if state["balance"] > ZERO]


def order_states(states: list[dict[str, object]], strategy: RepaymentStrategy) -> list[dict[str, object]]:
    if strategy is RepaymentStrategy.SNOWBALL:
        return sorted(states, key=lambda item: (item["balance"], -item["apr"]))
    if strategy is RepaymentStrategy.CUSTOM:
        return sorted(states, key=lambda item: (item["priority"], -item["apr"]))
    return sorted(states, key=lambda item: (-item["apr"], item["balance"]))


def merge_payments(payments: Iterable[Payment]) -> list[Payment]:
    merged: dict[str, Payment] = {}
    for payment in payments:
        existing = merged.get(payment.debt_name)
        if existing is None:
            merged[payment.debt_name] = payment
        else:
            merged[payment.debt_name] = Payment(
                payment.debt_name,
                quantize_money(existing.amount + payment.amount),
                existing.is_extra or payment.is_extra,
            )
    return sorted(merged.values(), key=lambda item: item.amount, reverse=True)


def money(value: Decimal | int | float | str) -> Decimal:
    return quantize_money(Decimal(str(value)))


def max_money(value: Decimal | int | float | str) -> Decimal:
    return max(ZERO, money(value))


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def month_label(start: date, offset: int) -> str:
    month_number = start.month + offset
    year = start.year + (month_number - 1) // 12
    month = (month_number - 1) % 12 + 1
    names = [
        "Jan", "Feb", "Mär", "Apr", "Mai", "Jun",
        "Jul", "Aug", "Sep", "Okt", "Nov", "Dez",
    ]
    return f"{names[month - 1]} {year}"


def format_eur(value: Decimal | int | float | str) -> str:
    amount = money(value)
    formatted = f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{formatted} €"
