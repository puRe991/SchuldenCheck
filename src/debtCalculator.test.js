import { describe, expect, it } from 'vitest';
import { calculatePlan, compareStrategies, scheduleToCsv } from './debtCalculator.js';

const debts = [
  { name: 'A', balance: 1000, apr: 20, minimumPayment: 50, priority: 2 },
  { name: 'B', balance: 500, apr: 5, minimumPayment: 25, priority: 1 },
];

describe('debt calculator', () => {
  it('creates a feasible repayment schedule', () => {
    const plan = calculatePlan({ debts, monthlyBudget: 250, strategy: 'avalanche' });

    expect(plan.feasible).toBe(true);
    expect(plan.payoffMonths).toBeGreaterThan(0);
    expect(plan.schedule.at(-1).remaining).toBeLessThan(0.01);
    expect(plan.totalInterest).toBeGreaterThan(0);
  });

  it('detects budgets below minimum payments', () => {
    const plan = calculatePlan({ debts, monthlyBudget: 40, strategy: 'snowball' });

    expect(plan.feasible).toBe(false);
    expect(plan.warning).toContain('Mindestzahlungen');
  });

  it('compares all configured strategies', () => {
    const comparisons = compareStrategies({ debts, monthlyBudget: 250 });

    expect(comparisons.map((entry) => entry.strategy)).toEqual(['avalanche', 'snowball', 'custom']);
  });

  it('exports schedule as semicolon separated csv', () => {
    const plan = calculatePlan({ debts, monthlyBudget: 250 });
    const csv = scheduleToCsv(plan);

    expect(csv).toContain('"Monat";"Restschuld"');
    expect(csv).toContain('A:');
  });
});
