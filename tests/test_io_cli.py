import json
from pathlib import Path

from schuldencheck.cli import main
from schuldencheck.io import load_debts, plan_to_csv
from schuldencheck.calculator import calculate_plan


def test_loads_debts_from_json(tmp_path):
    source = tmp_path / "debts.json"
    source.write_text(json.dumps({"debts": [{"name": "Karte", "balance": "100", "apr": "10", "minimum_payment": "20"}]}), encoding="utf-8")

    debts = load_debts(source)

    assert debts[0].name == "Karte"
    assert str(debts[0].balance) == "100.00"


def test_writes_plan_to_csv(tmp_path):
    target = tmp_path / "plan.csv"
    plan = calculate_plan([load_debts(Path("examples/schulden.json"))[0]], "500", start_year=2026, start_month=1)

    plan_to_csv(plan, target)

    assert target.read_text(encoding="utf-8").startswith("Monat;Restschuld;Zinsen")


def test_cli_compare_outputs_table(capsys):
    exit_code = main(["--budget", "750", "--compare", "--start-year", "2026", "--start-month", "1"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Zinslawine" in captured.out
    assert "Schneeball" in captured.out
