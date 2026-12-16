# Method registry

Primary development checklist and interview-review reference.

Status values: `NOT STARTED` · `IN PROGRESS` · `IMPLEMENTED` · `VALIDATED` (independent test
passing) · `INFRA` (non-financial plumbing, implemented). Contractual source = indenture
section once identified; `TBD` until then. State mutation: **Y** = modifies state, **N** = pure.

## Core

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| core.terms | DealTerms | `from_config` | Map verified config to immutable terms | `DealConfig` | `DealTerms` | N | TBD (whole spec) | Round-trip from config; TBD fields stay None | NOT STARTED |
| core.terms | DealTerms | `require` | Refuse to use unverified terms | field name | value | N | — | Raises on None | INFRA |
| core.terms | DealTerms | `unverified_fields` | Phase 1 checklist | — | list | N | — | Lists None fields | INFRA |
| core.state | TransactionState | `copy` | Non-aliasing step semantics | — | new state | N | — | Mutating copy leaves original intact | NOT STARTED |
| core.results | PeriodCashflows | `total_sources` | Cash available | — | Money | N | Interest/Principal Proceeds defs | Equals sum of proceeds categories | NOT STARTED |
| core.results | PeriodCashflows | `total_uses` | Cash distributed | — | Money | N | Priority of Payments | Equals sum of payments + retained | NOT STARTED |
| core.results | SimulationResult | `tranche_cashflows` | Tranche cash flow table | — | DataFrame | N | — | Shape & totals tie to periods | NOT STARTED |
| core.results | SimulationResult | `to_frame` | Long-format export | — | DataFrame | N | — | Totals tie | NOT STARTED |

## Collateral

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| collateral.loan | Loan | `coupon_rate` | All-in coupon incl. floor | reference rate | Rate | N | Credit agreement (tape) | Floor binding / non-binding cases | NOT STARTED |
| collateral.loan | Loan | `accrue_interest` | Period interest income | start, end, ref rate | Money | Y | Day count; defaulted-asset accrual | Hand-calc ACT/360 example | NOT STARTED |
| collateral.loan | Loan | `calculate_scheduled_principal` | Amortization due | start, end | Money | N | Amortization schedule | Sum over life = original par | NOT STARTED |
| collateral.loan | Loan | `apply_prepayment` | Unscheduled paydown | amount | Money applied | Y | ASSUMPTIONS (SMM) | Capped at par; par reduces | NOT STARTED |
| collateral.loan | Loan | `apply_default` | Move par to default | date, amount | Money | Y | "Defaulted Obligation" | Par conservation | NOT STARTED |
| collateral.loan | Loan | `receive_recovery` | Recovery cash | amount | Money | Y | Proceeds classification | Defaulted par reduces | NOT STARTED |
| collateral.loan | Loan | `project_period` | One-period loan cash flows | dates, scenario, period | dict | Y | — | Components sum; par roll-forward | NOT STARTED |
| collateral.pool | CollateralPool | `add_loan` | Purchase / load | Loan | — | Y | — | Duplicate rejected | INFRA |
| collateral.pool | CollateralPool | `remove_loan` | Sale / payoff | loan_id | Loan | Y | — | Missing rejected | INFRA |
| collateral.pool | CollateralPool | `calculate_par_balance` | Aggregate Principal Balance | include_defaulted | Money | N | "Aggregate Principal Balance" | Worked example per definition | NOT STARTED |
| collateral.pool | CollateralPool | `aggregate_cashflows` | Pool cash flows | dates, scenario, period | dict | Y | — | Equals sum of loans | NOT STARTED |
| collateral.engine | CollateralCashflowEngine | `project_period` | Pool projection | pool, dates, scenario | dict | Y | — | Ties to pool aggregate | NOT STARTED |
| collateral.engine | CollateralCashflowEngine | `classify_proceeds` | Interest vs principal proceeds | raw collections | (dict, dict) | N | Proceeds definitions | Every dollar classified once | NOT STARTED |

## Liabilities

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| liabilities.tranche | Tranche | `accrue_interest` | Interest due | start, end, ref rate | Money | N | Note Interest Rate; day count | Hand-calc example | NOT STARTED |
| liabilities.tranche | Tranche | `pay_interest` | Apply interest cash | amount | Money used | Y | Application order | Shortfall carried correctly | NOT STARTED |
| liabilities.tranche | Tranche | `defer_interest` | PIK / deferral | amount | — | Y | Deferred interest provisions | Balance/deferred update | NOT STARTED |
| liabilities.tranche | Tranche | `pay_principal` | Apply principal cash | amount | Money used | Y | Principal application | Capped at balance | NOT STARTED |
| liabilities.capital_structure | CapitalStructure | `senior_to_or_pari` | Test denominators' class set | tranche_id | tuple | N | Coverage test defs | Ordering cases | INFRA |
| liabilities.capital_structure | CapitalStructure | `outstanding_balance` | OC denominator | through class | Money | N | Denominator definitions | Includes/excludes deferred interest per indenture | NOT STARTED |
| liabilities.accounts | TransactionAccounts | `deposit` / `withdraw` / `transfer` / `total` | Account ledger | account, amount | Money | Y | Accounts article | No overdraft; conservation | NOT STARTED |

## Compliance

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| compliance.metrics | PortfolioMetrics | `calculate_was` | Weighted Average Spread | pool | float | N | "Weighted Average Spread" | Worked example; trustee tie-out | NOT STARTED |
| compliance.metrics | PortfolioMetrics | `calculate_warf` | Weighted Average Rating Factor | pool | float | N | Rating factor table | Worked example | NOT STARTED |
| compliance.metrics | PortfolioMetrics | `calculate_wal` | Weighted Average Life | pool, as_of | years | N | "Weighted Average Life" | Worked example | NOT STARTED |
| compliance.metrics | PortfolioMetrics | `calculate_warr` | Weighted Average Recovery Rate | pool | float | N | Recovery matrices | Worked example | NOT STARTED |
| compliance.metrics | PortfolioMetrics | `calculate_diversity` | Diversity Score | pool | float | N | Diversity table | Published example | NOT STARTED |
| compliance.concentration | ConcentrationTests | `evaluate` | Concentration Limitations | pool | list[CheckOutcome] | N | "Concentration Limitations" | Boundary cases | NOT STARTED |
| compliance.concentration | ConcentrationTests | `evaluate_with_purchase` | Pro-forma test | pool, candidate | list | N | Reinvestment Criteria | Maintain-or-improve cases | NOT STARTED |
| compliance.eligibility | EligibilityTests | `evaluate` / `is_eligible` | Eligibility Criteria | loan, as_of | list / bool | N | "Eligibility Criteria" | One case per criterion | NOT STARTED |
| compliance.quality | CollateralQualityTests | `evaluate` | Collateral Quality Tests | metrics | list | N | "Collateral Quality Test" | Threshold cases | NOT STARTED |

## Coverage

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| coverage.adjustments | CollateralAdjustments | `calculate_ccc_adjustment` | CCC excess haircut | pool | Money | N | "CCC Excess" | Worked example incl. ordering rule | NOT STARTED |
| coverage.adjustments | CollateralAdjustments | `calculate_defaulted_asset_adjustment` | Defaulted carrying value | pool | Money | N | Defaulted Obligation valuation | Lesser-of cases | NOT STARTED |
| coverage.adjustments | CollateralAdjustments | `calculate_discount_obligation_adjustment` | Discount obligation haircut | pool | Money | N | "Discount Obligation" | Worked example | NOT STARTED |
| coverage.adjustments | CollateralAdjustments | `calculate_adjusted_par` | OC numerator | principal cash | Money | N | Adjusted collateral amount def. | Components reconcile | NOT STARTED |
| coverage.oc | OCTest | `calculate_ratio` | OC ratio | numerator, denominator | Ratio | N | OC Ratio definition | Hand-calc | NOT STARTED |
| coverage.oc | OCTest | `evaluate` | Pass/fail | numerator, denominator | CheckOutcome | N | OC threshold | Pass, fail, TBD-threshold cases | NOT STARTED |
| coverage.ic | ICTest | `calculate_ratio` | IC ratio | interest avail., due | Ratio | N | IC Ratio definition | Hand-calc | NOT STARTED |
| coverage.ic | ICTest | `evaluate` | Pass/fail incl. timing | values, period | CheckOutcome | N | IC threshold, first test date | Before/after first test period | NOT STARTED |

## Waterfall

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| waterfall.priority | InterestWaterfall | `execute` | Apply Interest Proceeds | cash, state, terms, period | WaterfallResult | Y | Interest Priority of Payments | Cash conservation; clause order; OC-cure diversion | NOT STARTED |
| waterfall.priority | PrincipalWaterfall | `execute` | Apply Principal Proceeds | cash, state, terms, period, interest result | WaterfallResult | Y | Principal Priority of Payments | Sequential paydown; shortfall cure | NOT STARTED |
| waterfall.priority | EnforcementWaterfall | `execute` | Post-acceleration priority | cash, state, terms, period | WaterfallResult | Y | Enforcement priority | Conservation; order | NOT STARTED |

## Lifecycle

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| lifecycle.reinvestment | ReinvestmentManager | `is_reinvestment_period` | Reinvestment permitted? | date, state | bool | N | "Reinvestment Period" | Boundary dates; early termination | NOT STARTED |
| lifecycle.reinvestment | ReinvestmentManager | `evaluate_purchase` | Reinvestment Criteria | candidate, state | bool | N | Reinvestment Criteria | Pass/fail cases | NOT STARTED |
| lifecycle.reinvestment | ReinvestmentManager | `reinvest` | Buy assets | cash, state, scenario, date | Money | Y | Reinvestment rules | Par × price = cash | NOT STARTED |

## Engine

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| engine.clo_engine | CLOEngine | `step` | One period | state, terms, scenario | (state, PeriodCashflows) | N (returns new) | Payment Date mechanics | Conservation; input not mutated | NOT STARTED |
| engine.clo_engine | CLOEngine | `run` | Full projection | initial state, terms, scenario | SimulationResult | N | Stated Maturity; redemption | Terminates; regression | NOT STARTED |
| engine.runner | SimulationRunner | `build` / `run` | Wire config → engine | config paths | SimulationResult | N | — | End-to-end smoke on synthetic | NOT STARTED |

## Extraction & data

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| extraction.html_parser | HTMLDocumentParser | `load` / `extract_text` / `extract_sections` / `extract_tables` | Parse filings | path | text / dict / frames | Y (cache) | — | Fixture HTML | NOT STARTED |
| extraction.regex_extractor | RegexExtractor | `extract` / `extract_defined_terms` | Candidate terms | text | list[ExtractedField] | N | Indenture wording | Matches manual spec | NOT STARTED |
| extraction.ai_extractor | AIExtractor | `extract` | Optional AI candidates | text, fields | list | N | — | Never sole source | NOT STARTED |
| data.config | — | `load_deal_config` / `load_scenario_config` | Safe config loading | path | model | N | — | Parse, reject unsafe YAML | INFRA |
| data.loaders | CollateralDataLoader | `read` / `validate` / `to_pool` | Loan tape ingestion | path, provenance | frame / issues / pool | N | — | Data-quality rules | NOT STARTED |
| data.snapshot | TransactionSnapshot | `save` / `load` / `diff` | Versioned data | — | path / snapshot / diff | N | — | Round-trip; diff detects change | NOT STARTED |

## Validation

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| validation.financial | FinancialValidator | `check_cash_conservation` | Sources = uses | PeriodCashflows | CheckOutcome | N | — | Detects injected break | NOT STARTED |
| validation.financial | FinancialValidator | `check_collateral_balances` | Par roll-forward | before, after, period | CheckOutcome | N | — | Detects injected break | NOT STARTED |
| validation.financial | FinancialValidator | `check_tranche_balances` | Note roll-forward | before, after, period | CheckOutcome | N | — | Detects injected break | NOT STARTED |
| validation.contractual | ContractualValidator | `check_source_coverage` | Traceability | DealConfig | list | N | — | Flags unsourced values | NOT STARTED |
| validation.contractual | ContractualValidator | `check_capital_structure` | Structure consistency | DealTerms | list | N | Capital structure | Totals tie | NOT STARTED |
| validation.contractual | ContractualValidator | `check_waterfall_definition` | Clause completeness | rules | list | N | Priorities | Missing clause detected | NOT STARTED |
| validation.reconciliation | ReconciliationEngine | `compare` | Model vs trustee | frames | frame | N | — | Tolerance logic | NOT STARTED |
| validation.reconciliation | ReconciliationEngine | `identify_first_difference` | Debug first break | comparison | row | N | — | Finds earliest | NOT STARTED |
| validation.reconciliation | ReconciliationEngine | `generate_exception_report` | Exception report | comparison, path | path | N | — | File written | NOT STARTED |

## Analytics

| Module | Class | Method | Financial purpose | Inputs | Outputs | State | Contractual source | Test requirement | Status |
|---|---|---|---|---|---|---|---|---|---|
| analytics.tranche_analytics | TrancheAnalytics | `weighted_average_life` | Tranche WAL | result | years | N | — | Bullet / amortizing cases | NOT STARTED |
| analytics.tranche_analytics | TrancheAnalytics | `yield_to_maturity` | IRR at price | price | Rate | N | — | Par-priced bond = coupon | NOT STARTED |
| analytics.tranche_analytics | TrancheAnalytics | `discount_margin` | Spread over curve | price | bps | N | — | Par-priced FRN = spread | NOT STARTED |
| analytics.tranche_analytics | TrancheAnalytics | `modified_duration` | Rate sensitivity | price | float | N | — | Finite-difference check | NOT STARTED |
| analytics.tranche_analytics | TrancheAnalytics | `principal_loss` | Writedown | result | fraction | N | — | Zero/full loss cases | NOT STARTED |
| analytics.scenarios | ScenarioRunner | `run_all` / `summary_table` | Multi-scenario | configs | dict / frame | N | — | Ordering monotonic in CDR (sanity) | NOT STARTED |
| analytics.reporting | ReportGenerator | `cashflow_report` / `compliance_report` / `scenario_report` | Reports | results | path | N | — | Files written, provenance header | NOT STARTED |
