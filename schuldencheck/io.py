"""Input/output helpers for SchuldenCheck."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .calculator import Debt, RepaymentPlan, format_eur


def load_debts(path: str | Path) -> list[Debt]:
    """Load debts from JSON or CSV.

    JSON expects a list of objects or an object with a ``debts`` list. CSV expects
    headers: ``name,balance,apr,minimum_payment,priority``. The German aliases
    ``restbetrag``, ``zins`` and ``mindestrate`` are accepted as well.
    """

    source = Path(path)
    if source.suffix.lower() == ".json":
        payload = json.loads(source.read_text(encoding="utf-8"))
        rows = payload["debts"] if isinstance(payload, dict) else payload
        return [debt_from_mapping(row) for row in rows]
    if source.suffix.lower() == ".csv":
        with source.open(newline="", encoding="utf-8") as handle:
            return [debt_from_mapping(row) for row in csv.DictReader(handle)]
    raise ValueError(f"Nicht unterstütztes Dateiformat: {source.suffix}. Bitte JSON oder CSV nutzen.")


def debt_from_mapping(row: dict[str, Any]) -> Debt:
    return Debt(
        name=str(value_for(row, "name", "bezeichnung", default="Schuld")),
        balance=value_for(row, "balance", "restbetrag", "saldo"),
        apr=value_for(row, "apr", "zins", "zinssatz"),
        minimum_payment=value_for(row, "minimum_payment", "mindestrate", "rate"),
        priority=int(value_for(row, "priority", "priorität", default=1)),
    ).normalized()


def value_for(row: dict[str, Any], *keys: str, default: Any = None) -> Any:
    normalized = {key.strip().lower(): value for key, value in row.items()}
    for key in keys:
        if key in normalized and normalized[key] not in (None, ""):
            return normalized[key]
    if default is not None:
        return default
    raise ValueError(f"Pflichtfeld fehlt. Erwartet eines von: {', '.join(keys)}")


def plan_to_csv(plan: RepaymentPlan, path: str | Path) -> None:
    target = Path(path)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["Monat", "Restschuld", "Zinsen", "Tilgung", "Unbenutztes Budget", "Zahlungen"])
        for row in plan.schedule:
            writer.writerow(
                [
                    row.label,
                    row.remaining_balance,
                    row.interest,
                    row.principal,
                    row.unused_budget,
                    " | ".join(f"{payment.debt_name}: {payment.amount}" for payment in row.payments),
                ]
            )


def render_summary(plan: RepaymentPlan) -> str:
    lines = [
        f"Strategie: {plan.strategy.label}",
        f"Machbar: {'ja' if plan.feasible else 'nein'}",
        f"Startschuld: {format_eur(plan.starting_balance)}",
        f"Monatlich verfügbar: {format_eur(plan.monthly_available)}",
        f"Mindestzahlungen: {format_eur(plan.minimum_required)}",
    ]
    if plan.feasible:
        lines.extend(
            [
                f"Schuldenfrei: {plan.debt_free_label} ({plan.payoff_months} Monate)",
                f"Gezahlte Zinsen: {format_eur(plan.total_interest)}",
                f"Gesamtzahlung: {format_eur(plan.total_paid)}",
            ]
        )
    if plan.warning:
        lines.append(f"Warnung: {plan.warning}")
    return "\n".join(lines)


def render_schedule(plan: RepaymentPlan, limit: int | None = 12) -> str:
    rows = plan.schedule if limit is None else plan.schedule[:limit]
    if not rows:
        return "Kein Zahlungsplan vorhanden."

    header = f"{'Monat':<10} {'Restschuld':>13} {'Zinsen':>10} {'Tilgung':>10}  Zahlungen"
    separator = "-" * len(header)
    body = [header, separator]
    for row in rows:
        payments = ", ".join(f"{payment.debt_name}: {format_eur(payment.amount)}" for payment in row.payments)
        body.append(
            f"{row.label:<10} {format_eur(row.remaining_balance):>13} "
            f"{format_eur(row.interest):>10} {format_eur(row.principal):>10}  {payments}"
        )
    if limit is not None and len(plan.schedule) > limit:
        body.append(f"… {len(plan.schedule) - limit} weitere Monate. Mit --all anzeigen.")
    return "\n".join(body)
