"""SchuldenCheck: Python tools for debt repayment planning."""

from .calculator import Debt, RepaymentPlan, RepaymentStrategy, calculate_plan, compare_strategies

__all__ = [
    "Debt",
    "RepaymentPlan",
    "RepaymentStrategy",
    "calculate_plan",
    "compare_strategies",
]
