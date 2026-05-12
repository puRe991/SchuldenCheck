export const STRATEGIES = {
  avalanche: 'Zinslawine',
  snowball: 'Schneeball',
  custom: 'Eigene Reihenfolge',
};

export function euro(value) {
  return new Intl.NumberFormat('de-DE', {
    style: 'currency',
    currency: 'EUR',
    maximumFractionDigits: 2,
  }).format(Number.isFinite(value) ? value : 0);
}

export function percent(value) {
  return new Intl.NumberFormat('de-DE', {
    style: 'percent',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format((Number.isFinite(value) ? value : 0) / 100);
}

export function monthLabel(index, startDate = new Date()) {
  const date = new Date(startDate.getFullYear(), startDate.getMonth() + index, 1);
  return new Intl.DateTimeFormat('de-DE', { month: 'short', year: 'numeric' }).format(date);
}

export function normalizeDebt(debt, index = 0) {
  return {
    id: debt.id || `debt-${index + 1}`,
    name: debt.name?.trim() || `Schuld ${index + 1}`,
    balance: Math.max(0, Number(debt.balance) || 0),
    apr: Math.max(0, Number(debt.apr) || 0),
    minimumPayment: Math.max(0, Number(debt.minimumPayment) || 0),
    priority: Number(debt.priority) || index + 1,
  };
}

export function sortDebts(debts, strategy) {
  const copy = [...debts];
  if (strategy === 'snowball') {
    return copy.sort((a, b) => a.balance - b.balance || b.apr - a.apr);
  }
  if (strategy === 'custom') {
    return copy.sort((a, b) => a.priority - b.priority || b.apr - a.apr);
  }
  return copy.sort((a, b) => b.apr - a.apr || a.balance - b.balance);
}

export function calculateMinimumRequired(debts) {
  return debts.reduce((sum, debt) => sum + Math.min(debt.balance, debt.minimumPayment), 0);
}

export function calculatePlan({ debts, monthlyBudget, extraPayment = 0, strategy = 'avalanche', startDate = new Date(), maxMonths = 600 }) {
  const normalizedDebts = debts.map(normalizeDebt).filter((debt) => debt.balance > 0);
  const baseBudget = Math.max(0, Number(monthlyBudget) || 0);
  const recurringExtra = Math.max(0, Number(extraPayment) || 0);
  const monthlyAvailable = baseBudget + recurringExtra;
  const minimumRequired = calculateMinimumRequired(normalizedDebts);

  if (!normalizedDebts.length) {
    return emptyPlan(startDate, strategy);
  }

  if (monthlyAvailable <= 0 || monthlyAvailable + 0.005 < minimumRequired) {
    return {
      ...emptyPlan(startDate, strategy),
      debts: normalizedDebts,
      monthlyAvailable,
      minimumRequired,
      feasible: false,
      warning: `Das monatliche Budget ${euro(monthlyAvailable)} deckt die Mindestzahlungen ${euro(minimumRequired)} nicht.`,
    };
  }

  const states = normalizedDebts.map((debt) => ({ ...debt, remaining: debt.balance, paidOffMonth: null }));
  const schedule = [];
  let totalInterest = 0;
  let totalPrincipal = 0;
  let month = 0;

  while (states.some((debt) => debt.remaining > 0.005) && month < maxMonths) {
    const activeDebts = states.filter((debt) => debt.remaining > 0.005);
    const monthPayments = [];
    let budgetLeft = monthlyAvailable;
    let monthInterest = 0;
    let monthPrincipal = 0;

    activeDebts.forEach((debt) => {
      const interest = debt.remaining * (debt.apr / 100 / 12);
      debt.remaining += interest;
      monthInterest += interest;
    });

    activeDebts.forEach((debt) => {
      const payment = Math.min(debt.remaining, debt.minimumPayment, budgetLeft);
      if (payment > 0) {
        debt.remaining -= payment;
        budgetLeft -= payment;
        monthPayments.push(paymentEntry(debt, payment, Math.min(payment, debt.balance), false));
        monthPrincipal += Math.max(0, payment - debt.remaining * 0);
      }
    });

    const orderedDebts = sortDebts(states.filter((debt) => debt.remaining > 0.005), strategy);
    for (const debt of orderedDebts) {
      if (budgetLeft <= 0.005) break;
      const payment = Math.min(debt.remaining, budgetLeft);
      debt.remaining -= payment;
      budgetLeft -= payment;
      monthPayments.push(paymentEntry(debt, payment, payment, true));
    }

    states.forEach((debt) => {
      if (debt.remaining <= 0.005 && debt.paidOffMonth === null) {
        debt.remaining = 0;
        debt.paidOffMonth = month;
      }
    });

    const totalRemaining = states.reduce((sum, debt) => sum + debt.remaining, 0);
    monthPrincipal = Math.max(0, monthPayments.reduce((sum, item) => sum + item.amount, 0) - monthInterest);
    totalInterest += monthInterest;
    totalPrincipal += monthPrincipal;

    schedule.push({
      month: month + 1,
      label: monthLabel(month, startDate),
      payments: mergePayments(monthPayments),
      interest: monthInterest,
      principal: monthPrincipal,
      remaining: totalRemaining,
      budgetUnused: Math.max(0, budgetLeft),
    });

    month += 1;
  }

  return {
    debts: states,
    schedule,
    strategy,
    feasible: states.every((debt) => debt.remaining <= 0.005),
    monthlyAvailable,
    minimumRequired,
    totalInterest,
    totalPrincipal,
    totalPaid: totalInterest + normalizedDebts.reduce((sum, debt) => sum + debt.balance, 0),
    payoffMonths: schedule.length,
    debtFreeDate: schedule.at(-1)?.label || monthLabel(0, startDate),
    warning: month >= maxMonths ? 'Der Plan überschreitet die maximale Berechnungsdauer.' : null,
  };
}

function paymentEntry(debt, amount, principal, extra) {
  return {
    debtId: debt.id,
    name: debt.name,
    amount,
    principal,
    extra,
  };
}

function mergePayments(payments) {
  const byDebt = new Map();
  payments.forEach((payment) => {
    const existing = byDebt.get(payment.debtId) || { ...payment, amount: 0, principal: 0, extra: false };
    existing.amount += payment.amount;
    existing.principal += payment.principal;
    existing.extra = existing.extra || payment.extra;
    byDebt.set(payment.debtId, existing);
  });
  return [...byDebt.values()].sort((a, b) => b.amount - a.amount);
}

function emptyPlan(startDate, strategy) {
  return {
    debts: [],
    schedule: [],
    strategy,
    feasible: true,
    monthlyAvailable: 0,
    minimumRequired: 0,
    totalInterest: 0,
    totalPrincipal: 0,
    totalPaid: 0,
    payoffMonths: 0,
    debtFreeDate: monthLabel(0, startDate),
    warning: null,
  };
}

export function compareStrategies(options) {
  return Object.keys(STRATEGIES).map((strategy) => ({
    strategy,
    label: STRATEGIES[strategy],
    plan: calculatePlan({ ...options, strategy }),
  }));
}

export function scheduleToCsv(plan) {
  const rows = [['Monat', 'Restschuld', 'Zinsen', 'Tilgung', 'Unbenutztes Budget', 'Zahlungen']];
  plan.schedule.forEach((row) => {
    rows.push([
      row.label,
      row.remaining.toFixed(2),
      row.interest.toFixed(2),
      row.principal.toFixed(2),
      row.budgetUnused.toFixed(2),
      row.payments.map((payment) => `${payment.name}: ${payment.amount.toFixed(2)}`).join(' | '),
    ]);
  });
  return rows.map((row) => row.map((cell) => `"${String(cell).replaceAll('"', '""')}"`).join(';')).join('\n');
}
