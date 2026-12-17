# Architecture

## Mathematical frame

`(S_{t+1}, CF_t) = F(S_t, Θ, X_t)` — Θ: immutable contractual terms (`DealTerms`); S: mutable
transaction state (`TransactionState`); X: scenario assumptions (`ScenarioAssumptions`); F: the
engine (`CLOEngine.step`); CF: period results (`PeriodCashflows`).

```python
next_state, period_cf = engine.step(state, terms, scenario)
```

## Separation of concerns

| Concern | Objects | Mutability |
|---|---|---|
| Contract | `DealTerms`, `TrancheTerms`, `LoanTerms`, `OCTest`, `ICTest`, `PaymentRule`, `FeeTerms`, `CollateralTerms` | frozen; nested collections frozen; amendments create new versions |
| State | `TransactionState` → `CollateralPool`/`Loan.state`, `CapitalStructure`/`Tranche.state`, `TransactionAccounts` | mutable; `copy()` per step |
| Assumptions | `ScenarioAssumptions` (from `ScenarioConfig`) | frozen; `with_overrides` |
| Calculation | `CollateralCashflowEngine`, `CollateralAdjustments`, `CoverageCalculator`, waterfalls, `ReinvestmentManager`, compliance tests | stateless |
| Orchestration | `CLOEngine`, `SimulationRunner`, `ScenarioRunner`, `MonteCarloRunner` | stateless |
| Results | `PeriodCashflows`, `SimulationResult`, `CheckOutcome`, `WaterfallResult` | data |
| Validation | `FinancialValidator`, `ContractualValidator`, `ReconciliationEngine` | stateless |
| Data | `DealConfig`, `CollateralDataLoader`, `TransactionSnapshot`, extraction pipeline | — |

## Design decisions (and why)

* **Composition over inheritance.** `Loan` = terms + state; the three waterfalls share one
  interpreter function instead of a base class, because inputs and cross-dependencies differ.
* **Contract as data.** Waterfall clauses, the Note Payment Sequence and coverage tests are
  configuration records; adding a deal means writing YAML, not Python.
* **Explicit config → domain conversion** (`build_domain_terms`); Pydantic wrappers never reach the
  engine.
* **No silent defaults.** Missing terms raise `UnverifiedTermError`; missing assumptions raise
  `MissingAssumptionError`; unsupported triggered clauses raise
  `UnsupportedContractualFeatureError`.
* **Targeted changes to the original skeleton** (documented): `DealTerms` gained tests, fees,
  collateral terms, rules and version history; `TrancheState.interest_shortfall` now holds interest
  outstanding before the waterfall (cleaner bookkeeping); `CheckOutcome` gained margin, source and
  data; `TransactionAccounts` refuses overdrafts; the waterfall `execute` methods accept a
  `WaterfallContext` (period information the contract needs: failing tests, fees due, RP status).

## Conventions

Units and calendars are defined in `core/conventions.py` (money in USD floats, rates as decimals,
spreads in bps, ratios as decimals; ACT/360, 30/360, ACT/365, ACT/ACT; weekend-only business days).
See [ASSUMPTIONS.md](ASSUMPTIONS.md).

## Package dependency graph (runtime)

```text
core  <-  collateral, liabilities  <-  compliance, coverage  <-  waterfall, lifecycle
      <-  validation.financial  <-  engine  <-  analytics, cli
data.config  <-  core.terms.from_config (lazy import), engine.runner, extraction.pipeline
```
