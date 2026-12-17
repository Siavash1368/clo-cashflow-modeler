# Class reference

| Package | Class | Role | Key members |
|---|---|---|---|
| core | `DealTerms` | Immutable contract | `from_config`, `require`, `payment_dates`, `determination_date`, `wal_test_limit`, `execution_issues`, `amend`, `tranche`, `secured_tranches` |
| core | `FeeTerms`, `CollateralTerms`, `EventOfDefaultParTest`, `UnresolvedProvision`, `Amendment` | Contract components | — |
| core | `TransactionState` | Mutable state | `copy`, `lifecycle_phase`, `unpaid_fees`, `accelerated` |
| core | `ScenarioAssumptions` | Assumptions | `cpr_for`, `cdr_for`, `reference_rate`, `require_recovery`, `with_overrides` |
| core | `PeriodCashflows`, `SimulationResult`, `CheckOutcome` | Results | `total_sources/uses`, `diverted_interest`, `to_frame`, `tranche_cashflows`, `trace_frame`, `validation_passed` |
| core | `SourceReference`, `VerificationStatus` | Provenance | `label`, `from_sourced`, `is_verified` |
| collateral | `LoanTerms`, `LoanState`, `Loan`, `PendingRecovery` | Loan | `coupon_rate`, `accrue_interest`, `calculate_scheduled_principal`, `apply_prepayment`, `apply_default`, `process_recoveries`, `liquidate`, `project_period`, `is_ccc`, `is_discount_obligation` |
| collateral | `CollateralPool` | Container + aggregation | `calculate_par_balance`, `defaulted_balance`, `aggregate_cashflows`, `copy`, `to_frame` |
| collateral | `CollateralCashflowEngine` | Projection + classification | `project_period`, `classify_proceeds`, `apply_rating_migration`, `mark_to_market` |
| liabilities | `TrancheTerms`, `TrancheState`, `Tranche` | Note class | `interest_rate`, `accrue_interest`, `record_interest_due`, `pay_interest`, `defer_interest`, `pay_deferred_interest`, `pay_principal`, `bond_factor` |
| liabilities | `CapitalStructure` | Ordered classes | `outstanding_balance`, `senior_to_or_pari`, `controlling_class` |
| liabilities | `TransactionAccounts` | Cash ledger | `deposit`, `withdraw`, `transfer`, `total` |
| liabilities | `apply_note_payment_sequence` | Sequence payments | — |
| compliance | `PortfolioMetrics` | WAS/WAC/WARF/WAL/WARR/diversity, distributions | `summary` |
| compliance | `ConcentrationTests`, `EligibilityTests`, `CollateralQualityTests` | Portfolio tests | `evaluate`, `evaluate_with_purchase`, `is_eligible` |
| coverage | `CollateralAdjustments` | ACPA | `breakdown`, `calculate_adjusted_par`, `ccc_excess_allocation`, `defaulted_carrying_value` |
| coverage | `OCTest`, `ICTest` | Tests | `calculate_ratio`, `evaluate`, `cure_amount`, `breach_amount` |
| coverage | `CoverageCalculator`, `CoverageInputs` | Evaluation + pro-forma cures | `evaluate`, `failing_groups`, `cure_amount` |
| waterfall | `PaymentRule`, `PaymentCategory`, `WaterfallContext`, `WaterfallResult` | Clause data | — |
| waterfall | `InterestWaterfall`, `PrincipalWaterfall`, `EnforcementWaterfall` | Priorities | `execute` (shared `execute_rules`) |
| lifecycle | `ReinvestmentManager`, `TransactionEvent`, `EventType` | Lifecycle | `is_reinvestment_period`, `reinvest`, `evaluate_purchase` |
| engine | `CLOEngine`, `SimulationRunner` | Orchestration | `step`, `run`, `from_terms`, `build` |
| extraction | `HTMLDocumentParser`, `RegexExtractor`, `ExtractedField`, `AIExtractor`, `LLMProvider`, `OfflineRegexProvider`, `ExtractionPipeline`, `ReviewDecision` | Documents → terms | see CLO11 in the handbook |
| data | `DealConfig`, `ScenarioConfig`, `Sourced`, `CollateralDataLoader`, `TransactionSnapshot` | Data management | `build_domain_terms`, `to_assumptions`, `load`, `apply_to_state` |
| validation | `FinancialValidator`, `ContractualValidator`, `ReconciliationEngine` | Controls | `validate_period`, `check_simulation_behaviour`, `compare` |
| analytics | `TrancheAnalytics`, `ScenarioRunner`, `MonteCarloRunner`, `ReportGenerator` | Outputs | `summary`, `irr`, `discount_margin`, `summary_table`, `scenario_report` |
