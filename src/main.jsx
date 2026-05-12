import React, { useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Download, PiggyBank, Plus, ShieldCheck, Trash2, TrendingDown, WalletCards } from 'lucide-react';
import {
  STRATEGIES,
  calculatePlan,
  compareStrategies,
  euro,
  percent,
  scheduleToCsv,
} from './debtCalculator.js';
import './styles.css';

const initialDebts = [
  { id: crypto.randomUUID(), name: 'Kreditkarte', balance: 4200, apr: 18.9, minimumPayment: 120, priority: 1 },
  { id: crypto.randomUUID(), name: 'Ratenkredit', balance: 9500, apr: 7.4, minimumPayment: 210, priority: 2 },
  { id: crypto.randomUUID(), name: 'Dispo', balance: 1350, apr: 12.2, minimumPayment: 60, priority: 3 },
];

function App() {
  const [debts, setDebts] = useState(initialDebts);
  const [monthlyBudget, setMonthlyBudget] = useState(650);
  const [extraPayment, setExtraPayment] = useState(100);
  const [strategy, setStrategy] = useState('avalanche');
  const [showAllMonths, setShowAllMonths] = useState(false);

  const plan = useMemo(
    () => calculatePlan({ debts, monthlyBudget, extraPayment, strategy }),
    [debts, monthlyBudget, extraPayment, strategy],
  );

  const comparisons = useMemo(
    () => compareStrategies({ debts, monthlyBudget, extraPayment }),
    [debts, monthlyBudget, extraPayment],
  );

  const visibleSchedule = showAllMonths ? plan.schedule : plan.schedule.slice(0, 12);

  function updateDebt(id, field, value) {
    setDebts((current) => current.map((debt) => (debt.id === id ? { ...debt, [field]: value } : debt)));
  }

  function addDebt() {
    setDebts((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        name: `Neue Schuld ${current.length + 1}`,
        balance: 1000,
        apr: 5,
        minimumPayment: 50,
        priority: current.length + 1,
      },
    ]);
  }

  function removeDebt(id) {
    setDebts((current) => current.filter((debt) => debt.id !== id));
  }

  function exportCsv() {
    const blob = new Blob([scheduleToCsv(plan)], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'schuldencheck-tilgungsplan.csv';
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main>
      <section className="hero">
        <div>
          <p className="eyebrow">SchuldenCheck</p>
          <h1>Plane deine Schuldentilgung nachvollziehbar und datenbasiert.</h1>
          <p className="hero-copy">
            Erfasse Kredite, Kreditkarten, Dispo oder private Darlehen. SchuldenCheck berechnet
            Tilgungspläne, vergleicht Zinslawine und Schneeball und zeigt dir deinen schuldenfreien Monat.
          </p>
          <div className="hero-actions">
            <a href="#rechner" className="button primary">Tilgungsplan erstellen</a>
            <button className="button secondary" type="button" onClick={exportCsv} disabled={!plan.schedule.length}>
              <Download size={18} /> CSV exportieren
            </button>
          </div>
        </div>
        <aside className="hero-card" aria-label="Zusammenfassung">
          <ShieldCheck size={36} />
          <span>Schuldenfrei bis</span>
          <strong>{plan.debtFreeDate}</strong>
          <small>{plan.payoffMonths} Monate · {euro(plan.totalInterest)} Zinsen</small>
        </aside>
      </section>

      <section className="stats-grid" aria-label="Kennzahlen">
        <Stat icon={<WalletCards />} label="Restschuld" value={euro(debts.reduce((sum, debt) => sum + Number(debt.balance || 0), 0))} />
        <Stat icon={<PiggyBank />} label="Monatlich verfügbar" value={euro(plan.monthlyAvailable)} />
        <Stat icon={<TrendingDown />} label="Mindestzahlungen" value={euro(plan.minimumRequired)} />
        <Stat icon={<ShieldCheck />} label="Gesamtaufwand" value={euro(plan.totalPaid)} />
      </section>

      <section id="rechner" className="panel calculator">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Eingaben</p>
            <h2>Schulden und Budget</h2>
          </div>
          <button className="button secondary" type="button" onClick={addDebt}><Plus size={18} /> Schuld hinzufügen</button>
        </div>

        <div className="controls">
          <NumberField label="Monatsbudget" value={monthlyBudget} onChange={setMonthlyBudget} prefix="€" />
          <NumberField label="Zusätzliche Sonderzahlung pro Monat" value={extraPayment} onChange={setExtraPayment} prefix="€" />
          <label>
            Tilgungsstrategie
            <select value={strategy} onChange={(event) => setStrategy(event.target.value)}>
              {Object.entries(STRATEGIES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </label>
        </div>

        {plan.warning && <p className="warning">{plan.warning}</p>}

        <div className="debt-list">
          {debts.map((debt, index) => (
            <article className="debt-card" key={debt.id}>
              <label>
                Name
                <input value={debt.name} onChange={(event) => updateDebt(debt.id, 'name', event.target.value)} />
              </label>
              <NumberField label="Restbetrag" value={debt.balance} onChange={(value) => updateDebt(debt.id, 'balance', value)} prefix="€" />
              <NumberField label="Zins p.a." value={debt.apr} onChange={(value) => updateDebt(debt.id, 'apr', value)} suffix="%" step="0.1" />
              <NumberField label="Mindestrate" value={debt.minimumPayment} onChange={(value) => updateDebt(debt.id, 'minimumPayment', value)} prefix="€" />
              <NumberField label="Priorität" value={debt.priority ?? index + 1} onChange={(value) => updateDebt(debt.id, 'priority', value)} />
              <button className="icon-button" type="button" aria-label={`${debt.name} löschen`} onClick={() => removeDebt(debt.id)}>
                <Trash2 size={18} />
              </button>
            </article>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Vergleich</p>
            <h2>Welche Strategie spart am meisten?</h2>
          </div>
        </div>
        <div className="comparison-grid">
          {comparisons.map(({ strategy: key, label, plan: comparison }) => (
            <button
              type="button"
              className={`comparison-card ${strategy === key ? 'active' : ''}`}
              key={key}
              onClick={() => setStrategy(key)}
            >
              <span>{label}</span>
              <strong>{comparison.payoffMonths || '–'} Monate</strong>
              <small>{euro(comparison.totalInterest)} Zinsen · effektiv {percent(comparison.totalInterest / Math.max(1, comparison.totalPaid) * 100)}</small>
            </button>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Plan</p>
            <h2>Monatlicher Tilgungsplan</h2>
          </div>
          <button className="button secondary" type="button" onClick={() => setShowAllMonths((value) => !value)}>
            {showAllMonths ? 'Nur 12 Monate anzeigen' : 'Alle Monate anzeigen'}
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Monat</th>
                <th>Zahlungen</th>
                <th>Zinsen</th>
                <th>Tilgung</th>
                <th>Restschuld</th>
              </tr>
            </thead>
            <tbody>
              {visibleSchedule.map((row) => (
                <tr key={row.month}>
                  <td>{row.label}</td>
                  <td>{row.payments.map((payment) => `${payment.name}: ${euro(payment.amount)}`).join(', ')}</td>
                  <td>{euro(row.interest)}</td>
                  <td>{euro(row.principal)}</td>
                  <td>{euro(row.remaining)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

function Stat({ icon, label, value }) {
  return <article className="stat">{icon}<span>{label}</span><strong>{value}</strong></article>;
}

function NumberField({ label, value, onChange, prefix, suffix, step = '1' }) {
  return (
    <label>
      {label}
      <div className="number-input">
        {prefix && <span>{prefix}</span>}
        <input type="number" min="0" step={step} value={value} onChange={(event) => onChange(Number(event.target.value))} />
        {suffix && <span>{suffix}</span>}
      </div>
    </label>
  );
}

createRoot(document.getElementById('root')).render(<App />);
