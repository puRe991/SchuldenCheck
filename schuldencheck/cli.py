"""Command line interface for SchuldenCheck."""

from __future__ import annotations

import argparse
from decimal import Decimal

from .calculator import Debt, RepaymentStrategy, calculate_plan, compare_strategies, format_eur
from .io import load_debts, plan_to_csv, render_schedule, render_summary

DEMO_DEBTS = [
    Debt("Kreditkarte", "4200", "18.9", "120", 1),
    Debt("Ratenkredit", "9500", "7.4", "210", 2),
    Debt("Dispo", "1350", "12.2", "60", 3),
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="schuldencheck",
        description="Python-Software zur Planung von Schuldentilgungen.",
    )
    parser.add_argument("--input", "-i", help="JSON- oder CSV-Datei mit Schulden. Ohne Datei werden Demodaten genutzt.")
    parser.add_argument("--budget", "-b", required=True, help="Monatliches Tilgungsbudget in Euro.")
    parser.add_argument("--extra", default="0", help="Optionale wiederkehrende Sonderzahlung pro Monat.")
    parser.add_argument(
        "--strategy",
        "-s",
        choices=[strategy.value for strategy in RepaymentStrategy],
        default=RepaymentStrategy.AVALANCHE.value,
        help="Tilgungsstrategie: avalanche=Zinslawine, snowball=Schneeball, custom=eigene Priorität.",
    )
    parser.add_argument("--compare", action="store_true", help="Alle Strategien vergleichen.")
    parser.add_argument("--start-year", type=int, help="Startjahr des Plans, z. B. 2026.")
    parser.add_argument("--start-month", type=int, choices=range(1, 13), metavar="1-12", help="Startmonat des Plans.")
    parser.add_argument("--csv", help="Tilgungsplan als CSV an diesen Pfad schreiben.")
    parser.add_argument("--all", action="store_true", help="Den vollständigen Zahlungsplan ausgeben statt nur 12 Monate.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    debts = load_debts(args.input) if args.input else DEMO_DEBTS

    if args.compare:
        plans = compare_strategies(
            debts,
            Decimal(args.budget),
            extra_payment=Decimal(args.extra),
            start_year=args.start_year,
            start_month=args.start_month,
        )
        print(render_comparison(plans))
        return 0

    plan = calculate_plan(
        debts,
        Decimal(args.budget),
        extra_payment=Decimal(args.extra),
        strategy=args.strategy,
        start_year=args.start_year,
        start_month=args.start_month,
    )
    print(render_summary(plan))
    print()
    print(render_schedule(plan, limit=None if args.all else 12))

    if args.csv:
        plan_to_csv(plan, args.csv)
        print(f"\nCSV exportiert: {args.csv}")
    return 0 if plan.feasible else 2


def render_comparison(plans) -> str:
    lines = [f"{'Strategie':<18} {'Monate':>8} {'Zinsen':>14} {'Gesamt':>14} {'Schuldenfrei':>14}", "-" * 72]
    feasible_plans = [plan for plan in plans if plan.feasible]
    best_interest = min((plan.total_interest for plan in feasible_plans), default=None)
    for plan in plans:
        marker = " *" if best_interest is not None and plan.total_interest == best_interest and plan.feasible else ""
        lines.append(
            f"{plan.strategy.label:<18} {str(plan.payoff_months) if plan.feasible else 'n/a':>8} "
            f"{format_eur(plan.total_interest):>14} {format_eur(plan.total_paid):>14} "
            f"{(plan.debt_free_label or 'n/a'):>14}{marker}"
        )
    lines.append("* niedrigste Zinskosten")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
