# Technical walkthrough

## 1. Repository architecture

```text
src/clo_modeler/
  core/        conventions (units, day counts, calendars, rate conversion), provenance,
               terms (DealTerms + FeeTerms/CollateralTerms/...), state, scenario, results
  collateral/  loan (LoanTerms, LoanState, Loan), pool, engine (projection + proceeds classification)
  liabilities/ tranche, capital_structure, accounts, payment_sequence
  compliance/  metrics, concentration, eligibility, quality
  coverage/    adjustments (ACPA), oc, ic, calculator (pro-forma cures)
  waterfall/   rules (PaymentRule, WaterfallContext, WaterfallResult), priority (interpreter)
  lifecycle/   events, reinvestment
  engine/      clo_engine (step/run), runner (config -> objects -> run)
  extraction/  html_parser, normalize, regex_extractor, ai_extractor, pipeline
  data/        config (Pydantic schemas + build_domain_terms), loaders, synthetic, snapshot
  validation/  financial (invariants), contractual, reconciliation
  analytics/   tranche_analytics, scenarios, monte_carlo, reporting
  cli.py       python -m clo_modeler run | demo | validate | extract
```

Dependency rule: `core` imports nothing upward at runtime; `engine` composes everything;
`analytics` and `cli` sit on top.

## 2. Class composition

| Object | Composed of | Mutable? |
|---|---|---|
| `DealTerms` | `TrancheTerms`, `OCTest`/`ICTest`, `FeeTerms`, `CollateralTerms`, `PaymentRule` tuples, `SourceReference` map | No (frozen, nested collections frozen) |
| `TransactionState` | `CollateralPool` (of `Loan`), `CapitalStructure` (of `Tranche`), `TransactionAccounts`, unpaid fees, events | Yes; `copy()` is deep |
| `Loan` / `Tranche` | immutable terms + mutable state | state only |
| `CLOEngine` | `CollateralCashflowEngine`, three waterfalls, `ReinvestmentManager`, `ConcentrationTests`, `CollateralQualityTests`, `FinancialValidator` | stateless |

## 3. The period step (`CLOEngine.step`)

1. Dates: Payment Date `t`, Interest Accrual Period `[PD_{t-1}, PD_t)`, Collection Period ending
   on the Determination Date (10 Business Days earlier; final period ends at Stated Maturity).
2. Lifecycle: Reinvestment Period on the Payment Date (inclusive end), Optional Redemption
   feasibility (§9.2(b)), Stated Maturity.
3. Collateral: migration, defaults, recoveries, interest, scheduled principal, prepayment;
   liquidation on redemption/maturity.
4. Proceeds deposited to the Interest and Principal Collection subaccounts.
5. Obligations: note interest recorded as due; fees due incl. the Administrative Expense Cap.
6. Coverage tests on the Determination Date (pre-payment balances, principal cash in ACPA).
7. Interest then principal waterfall (or enforcement priority).
8. Reinvestment of cash released by principal clause (L).
9. Deferral of unpaid interest on deferrable classes, Events of Default, acceleration, unpaid fees.
10. Validation of the period; result stored.

## 4. Financial algorithms

* **Day counts** — `year_fraction` (ACT/360, ACT/365, 30/360 bond basis, ACT/ACT ISDA).
* **Rate conversion** — `p = 1 - (1 - annual)^t` (SMM/MDR); `t = days/365` per Collection Period.
* **Loan period** — default on beginning par -> recoveries due -> interest on survivors ->
  scheduled principal (instalments scaled to current/scheduled balance) -> prepayment.
* **ACPA** — loan-level category values with the "lowest category" rule; CCC Excess by ascending
  Market Value.
* **Cure solver** — bisection (one-cent tolerance) on the paydown `X` applied through the Note
  Payment Sequence to a copy of the capital structure; OC numerator reduced by `X` only when the
  cash is principal cash; IC denominator scaled by post/pre balance ratios.
* **Waterfall interpreter** — evaluates each clause's condition, computes the amount due from
  state/context, pays `min(cash, due, cap)`, pro-rates consecutive clauses sharing a
  `pro_rata_group`, records a trace row.
* **Analytics** — Brent's method for IRR and discount margin with bracket checks and sign-change
  diagnostics; modified duration by symmetric bump.

## 5. Contractual rule representation

```yaml
- {step_id: "I(F)", description: "Class A/B Coverage Test cure via Note Payment Sequence",
   category: coverage_test_cure, condition: "coverage_fail:A/B", params: {group: A/B},
   source: SRC-001, section: "§11.1(a)(i)(F)", status: verified}
```

Transaction-specific configurations must cite a verified section for every clause
(`DealTerms.execution_issues`). Unknown conditions raise; a clause marked `other` (e.g. S&P
rating-confirmation failure) raises if its condition is ever true, so unsupported provisions
cannot be skipped silently.

## 6. Scenario engine

`ScenarioConfig` (YAML, with `extends:` inheritance) -> `ScenarioAssumptions` (immutable). Vectors
override flat rates per period. `ScenarioRunner` builds a fresh initial state per scenario
(scenario independence is tested). `MonteCarloRunner` reruns the engine with stochastic
whole-loan defaults and path seeds, reporting running means and standard errors.

## 7. Validation strategy

See [VALIDATION_FRAMEWORK.md](VALIDATION_FRAMEWORK.md): independent benchmarks, per-period
invariants, contractual-behaviour checks, extraction cross-check, external balance check.

## 8. Numerical examples

| Example | Calculation | Engine |
|---|---|---|
| Loan interest | 1,000,000 × (3.00% + 3.50%) × 90/360 | 16,250.00 |
| Floor binding | 1,000,000 × (1.00% + 3.50%) × 0.25 | 11,250.00 |
| MFIC A-1 first coupon | 304.5m × 5.23% × 149/360 | 6,591,325.42 |
| OC cure (interest) | 80m − 92m/1.2 | 3,333,333.33 |
| OC cure (principal cash) | (1.2×80m − 92m)/0.2 | 20,000,000.00 |
| CCC Excess adjustment | 12m×0.40 + 0.5m×0.20 | 4,900,000.00 |
| Portfolio WAS | (100×3% + 200×4% + 300×5%)/600 | 4.3333% |
