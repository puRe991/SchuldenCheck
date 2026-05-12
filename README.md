# SchuldenCheck

SchuldenCheck ist eine **Python-basierte Schuldentilgungssoftware** für private Haushalte. Sie berechnet Tilgungspläne, vergleicht Strategien und exportiert Zahlungspläne – ohne Web-App und ohne zwingende Drittanbieter-Abhängigkeiten.

## Funktionen

- Schulden aus JSON oder CSV laden
- Restbetrag, Jahreszins, Mindestrate und eigene Priorität je Schuld erfassen
- Monatliches Budget und wiederkehrende Sonderzahlungen berücksichtigen
- Strategien vergleichen:
  - **Zinslawine**: zusätzliches Geld zuerst auf den höchsten Zinssatz
  - **Schneeball**: zusätzliches Geld zuerst auf die kleinste Restschuld
  - **Eigene Reihenfolge**: zusätzliches Geld nach Priorität
- Monatlichen Tilgungsplan mit Zahlungen, Zinsen, Tilgung und Restschuld ausgeben
- Warnung, wenn das Budget die Mindestzahlungen nicht deckt
- CSV-Export des vollständigen Tilgungsplans
- Testbare Python-Bibliothek für spätere GUI-, Desktop- oder API-Erweiterungen

## Installation für Entwicklung

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

## Schnellstart mit Demodaten

```bash
python -m schuldencheck.cli --budget 750 --extra 100 --strategy avalanche
```

## Eigene Daten verwenden

Beispiel `examples/schulden.json`:

```json
{
  "debts": [
    { "name": "Kreditkarte", "balance": "4200", "apr": "18.9", "minimum_payment": "120", "priority": 1 }
  ]
}
```

Aufruf:

```bash
python -m schuldencheck.cli --input examples/schulden.json --budget 750 --extra 100 --strategy avalanche --csv tilgungsplan.csv
```

Strategien vergleichen:

```bash
python -m schuldencheck.cli --input examples/schulden.json --budget 750 --extra 100 --compare
```

## Tests

```bash
python -m pytest
```
