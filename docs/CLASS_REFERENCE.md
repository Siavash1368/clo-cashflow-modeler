# Class reference

Status legend: **INFRA** = structural code implemented (construction, validation, containers);
**NOT STARTED** = financial behaviour unimplemented (raises `FinancialLogicNotImplementedError`).

## core

### `DealTerms` — `clo_modeler/core/terms.py`
- **Responsibility:** immutable deal-level contractual terms (identity, dates, tranches).
- **Attributes:** `deal_id`, `issuer_name`, `closing_date`, `currency`, `first_payment_date`,
  `payment_frequency_months`, `reinvestment_period_end`, `non_call_period_end`,
  `stated_maturity`, `tranches: tuple[TrancheTerms]`, `sources: Mapping[str, SourceReference]`.
- **Methods:** `unverified_fields()`, `require(name)` (INFRA); `from_config()` (NOT STARTED).
- **Dependencies:** `core.conventions`, `core.provenance`; `TrancheTerms` (typing only).
- **State ownership:** none (frozen). **Status:** INFRA.

### `TransactionState` — `core/state.py`
- **Responsibility:** mutable snapshot of the deal at a date.
- **Attributes:** `as_of_date`, `period`, `pool`, `capital_structure`, `accounts`,
  `in_reinvestment_period`, `event_of_default`, `events`.
- **Methods:** `copy()` (NOT STARTED).
- **Dependencies:** collateral, liabilities, lifecycle (typing only).
- **State ownership:** owns pool, capital structure, accounts. **Status:** INFRA.

### `ScenarioAssumptions` — `core/scenario.py`
- **Responsibility:** analyst assumptions (CPR, CDR, recovery, lag, rate curve, reinvestment).
- **Methods:** structural validation only. **State:** none (frozen). **Status:** INFRA.

### `PeriodCashflows` — `core/results.py`
- **Responsibility:** one period's proceeds, payments, deferrals, fees, test outcomes, trace.
- **Methods:** `total_sources()`, `total_uses()` (NOT STARTED). **Status:** INFRA.

### `SimulationResult` — `core/results.py`
- **Responsibility:** ordered `PeriodCashflows` plus run metadata.
- **Methods:** `n_periods` (INFRA); `tranche_cashflows()`, `to_frame()` (NOT STARTED).

## collateral

### `LoanTerms` / `LoanState` / `Loan` — `collateral/loan.py`
- **Responsibility:** one obligation's contract terms (frozen), its evolving balances
  (mutable), and the behaviour combining them.
- **LoanTerms attributes:** `loan_id`, `obligor`, `original_par`, `maturity_date`, `rate_type`,
  `spread_bps`, `fixed_coupon`, `reference_rate_floor`, `day_count`,
  `payment_frequency_months`, `industry`, `rating_moodys`, `rating_sp`, `is_senior_secured`,
  `amortization`.
- **LoanState attributes:** `current_par`, `accrued_interest`, `is_defaulted`, `default_date`,
  `defaulted_par`, `market_price`, current ratings.
- **Loan methods:** `coupon_rate`, `accrue_interest`, `calculate_scheduled_principal`,
  `apply_prepayment`, `apply_default`, `receive_recovery`, `project_period` (all NOT STARTED).
- **State ownership:** `Loan` owns its `LoanState`.

### `CollateralPool` — `collateral/pool.py`
- **Responsibility:** container of loans; pool-level aggregates.
- **Methods:** `add_loan`, `remove_loan`, `get`, iteration (INFRA);
  `calculate_par_balance`, `aggregate_cashflows` (NOT STARTED).
- **State ownership:** owns its loans.

### `CollateralCashflowEngine` — `collateral/engine.py`
- **Responsibility:** project pool cash for a period and classify it into proceeds.
- **Methods:** `project_period`, `classify_proceeds` (NOT STARTED). **State:** none.

## liabilities

### `TrancheTerms` / `TrancheState` / `Tranche` — `liabilities/tranche.py`
- **TrancheTerms:** `tranche_id`, `priority_rank`, `original_balance`, `rate_type`, `spread_bps`,
  `fixed_coupon`, `day_count`, `is_deferrable`, `is_subordinated`, `stated_maturity`.
- **TrancheState:** `current_balance`, `interest_shortfall`, `deferred_interest`, cumulative paid.
- **Tranche methods:** `accrue_interest`, `pay_interest`, `defer_interest`, `pay_principal`
  (NOT STARTED). **State:** owns its `TrancheState`.

### `CapitalStructure` — `liabilities/capital_structure.py`
- **Responsibility:** seniority-ordered tranches.
- **Methods:** `get`, `senior_to_or_pari`, iteration (INFRA); `outstanding_balance` (NOT STARTED).

### `TransactionAccounts` — `liabilities/accounts.py`
- **Responsibility:** trustee account ledger (names supplied from the indenture).
- **Methods:** `balances` (INFRA); `deposit`, `withdraw`, `transfer`, `total` (NOT STARTED).

## compliance

| Class | Module | Methods | Status |
|---|---|---|---|
| `PortfolioMetrics` | `compliance/metrics.py` | `calculate_was`, `calculate_warf`, `calculate_wal`, `calculate_warr`, `calculate_diversity` | NOT STARTED |
| `ConcentrationTests` | `compliance/concentration.py` | `evaluate`, `evaluate_with_purchase`; attr `limits` | NOT STARTED |
| `EligibilityTests` | `compliance/eligibility.py` | `evaluate`, `is_eligible` | NOT STARTED |
| `CollateralQualityTests` | `compliance/quality.py` | `evaluate`; attr `thresholds` | NOT STARTED |

All read a `CollateralPool`; none owns state.

## coverage

| Class | Module | Attributes | Methods | Status |
|---|---|---|---|---|
| `CollateralAdjustments` | `coverage/adjustments.py` | `pool` | `calculate_ccc_adjustment`, `calculate_defaulted_asset_adjustment`, `calculate_discount_obligation_adjustment`, `calculate_adjusted_par` | NOT STARTED |
| `OCTest` (frozen) | `coverage/oc.py` | `name`, `tranche_id`, `threshold`, `source_section` | `calculate_ratio`, `evaluate` | NOT STARTED |
| `ICTest` (frozen) | `coverage/ic.py` | + `first_test_period` | `calculate_ratio`, `evaluate` | NOT STARTED |

## waterfall

| Class | Module | Notes | Status |
|---|---|---|---|
| `PaymentRule` (frozen) | `waterfall/rules.py` | `step_id`, `description`, `category`, `payee`, `cap`, `condition`, `pro_rata_group`, `source_section`, `params` | INFRA |
| `WaterfallResult` | `waterfall/rules.py` | `payments`, `unpaid`, `remaining_cash`, `trace` | INFRA |
| `InterestWaterfall` | `waterfall/priority.py` | `rules`; `execute()` | NOT STARTED |
| `PrincipalWaterfall` | `waterfall/priority.py` | `rules`; `execute(..., interest_result)` | NOT STARTED |
| `EnforcementWaterfall` | `waterfall/priority.py` | `rules`; `execute()` | NOT STARTED |

Waterfalls own no state; they mutate the `TransactionState` passed to `execute`.

## lifecycle

| Class | Module | Methods | Status |
|---|---|---|---|
| `ReinvestmentManager` | `lifecycle/reinvestment.py` | `is_reinvestment_period`, `evaluate_purchase`, `reinvest` | NOT STARTED |
| `TransactionEvent` (frozen) | `lifecycle/events.py` | record: `event_type`, `event_date`, `period`, `source_section`, `data` | INFRA |

## engine

| Class | Module | Methods | Status |
|---|---|---|---|
| `CLOEngine` | `engine/clo_engine.py` | `step`, `run`; composes collateral engine, waterfalls, tests, reinvestment | NOT STARTED |
| `SimulationRunner` | `engine/runner.py` | `build`, `run` (one deal × one scenario) | NOT STARTED |

## extraction and data

| Class | Module | Methods | Status |
|---|---|---|---|
| `HTMLDocumentParser` | `extraction/html_parser.py` | `load`, `extract_text`, `extract_sections`, `extract_tables` | NOT STARTED |
| `RegexExtractor` | `extraction/regex_extractor.py` | `extract`, `extract_defined_terms` | NOT STARTED |
| `AIExtractor` | `extraction/ai_extractor.py` | `extract` (interface only; no provider) | NOT STARTED |
| `DealConfig`, `ScenarioConfig` | `data/config.py` | `load_deal_config`, `load_scenario_config`, `tbd_fields` | INFRA |
| `CollateralDataLoader` | `data/loaders.py` | `read`, `validate`, `to_pool` | NOT STARTED |
| `TransactionSnapshot` | `data/snapshot.py` | `save`, `load`, `diff` | NOT STARTED |

## validation

| Class | Module | Methods | Status |
|---|---|---|---|
| `FinancialValidator` | `validation/financial.py` | `check_cash_conservation`, `check_collateral_balances`, `check_tranche_balances` | NOT STARTED |
| `ContractualValidator` | `validation/contractual.py` | `check_source_coverage`, `check_capital_structure`, `check_waterfall_definition` | NOT STARTED |
| `ReconciliationEngine` | `validation/reconciliation.py` | `compare`, `identify_first_difference`, `generate_exception_report` | NOT STARTED |

## analytics

| Class | Module | Methods | Status |
|---|---|---|---|
| `TrancheAnalytics` | `analytics/tranche_analytics.py` | `weighted_average_life`, `yield_to_maturity`, `discount_margin`, `modified_duration`, `principal_loss` | NOT STARTED |
| `ScenarioRunner` | `analytics/scenarios.py` | `run_all`, `summary_table` | NOT STARTED |
| `ReportGenerator` | `analytics/reporting.py` | `cashflow_report`, `compliance_report`, `scenario_report` | NOT STARTED |
