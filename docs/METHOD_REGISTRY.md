# Method registry

Status of every financial method. **Done** = implemented, executed and covered by tests;
"Benchmark" names the independent hand calculation where one exists
(`tests/benchmarks/test_independent_benchmarks.py`).

| Class.method | Status | Contractual basis | Evidence |
|---|---|---|---|
| `DealTerms.from_config` | Done | config → domain | test_config |
| `DealTerms.payment_dates` / `determination_date` | Done | §1.1 Payment Date, Collection Period | test_conventions_and_core |
| `DealTerms.require` / `execution_issues` / `amend` | Done | provenance controls | test_conventions_and_core |
| `TransactionState.copy` | Done | — | integration (step does not mutate) |
| `PeriodCashflows.total_sources` / `total_uses` | Done | cash identity | test_conventions_and_core |
| `SimulationResult.tranche_cashflows` / `to_frame` / `coverage_frame` / `trace_frame` | Done | — | integration, notebooks |
| `year_fraction`, `annual_to_periodic_rate`, `add_months`, business days | Done | §2.7(g) | test_conventions_and_core |
| `Loan.coupon_rate` / `accrue_interest` | Done | — | Benchmark 1 |
| `Loan.calculate_scheduled_principal` | Done | — | test_collateral_liabilities |
| `Loan.apply_prepayment` / `apply_default` / `receive_recovery` / `process_recoveries` | Done | Interest Proceeds proviso | Benchmark 2 |
| `Loan.project_period` | Done | event ordering A-012 | Benchmark (CDR/CPR quarter) |
| `CollateralPool.calculate_par_balance` / `aggregate_cashflows` | Done | Collateral Principal Amount | Benchmark 2 |
| `CollateralCashflowEngine.project_period` / `classify_proceeds` | Done | §1.1 proceeds | L03 |
| `Tranche.accrue_interest` / `pay_interest` / `defer_interest` / `pay_deferred_interest` / `pay_principal` | Done | §2.7(a),(g) | Benchmarks 4–5 |
| `CapitalStructure.outstanding_balance` / `controlling_class` | Done | OC denominator; Controlling Class | test_collateral_liabilities |
| `TransactionAccounts.deposit` / `withdraw` / `transfer` / `total` | Done | §10.2 | test_collateral_liabilities |
| `apply_note_payment_sequence` | Done | Note Payment Sequence | test_collateral_liabilities |
| `PortfolioMetrics.calculate_was/wac/warf/wal/warr/diversity` | Done (WARF, diversity illustrative) | quality-test inputs | Benchmark 3 |
| `ConcentrationTests.evaluate` / `evaluate_with_purchase` | Done | Concentration Limitations | test_compliance_coverage |
| `EligibilityTests.evaluate` / `is_eligible` | Done (observable subset) | Eligibility Criteria | test_compliance_coverage |
| `CollateralQualityTests.evaluate` | Done (WAL test; others illustrative) | WAL Test | test_compliance_coverage |
| `CollateralAdjustments.calculate_ccc_adjustment` / `defaulted` / `discount` / `calculate_adjusted_par` | Done | ACPA, CCC Excess | test_compliance_coverage |
| `OCTest.calculate_ratio` / `evaluate` / `cure_amount` / `breach_amount` | Done | OC Ratio | Benchmark 6 |
| `ICTest.calculate_ratio` / `evaluate` | Done | IC Ratio | test_compliance_coverage |
| `CoverageCalculator.evaluate` / `cure_amount` | Done | clauses (F)/(H)/(K), (B)/(D)/(G) | Benchmarks 6–7 |
| `InterestWaterfall.execute` | Done | §11.1(a)(i) | Benchmarks 4, 7 |
| `PrincipalWaterfall.execute` | Done | §11.1(a)(ii) | Benchmarks 8–9 |
| `EnforcementWaterfall.execute` | Done | §11.1(a)(iii) | Benchmark 10 |
| `ReinvestmentManager.is_reinvestment_period` / `evaluate_purchase` / `reinvest` | Done | Reinvestment Period, §12.2 | Benchmark 9 |
| `CLOEngine.step` / `run` / `from_terms` | Done | sequencing | full-life benchmark; integration |
| `SimulationRunner.build` / `run` | Done | — | integration |
| `HTMLDocumentParser.load/extract_text/extract_sections/extract_tables` | Done | — | test_extraction |
| `RegexExtractor.extract` / `extract_defined_terms` | Done | Article I | test_extraction (real indenture when present) |
| `AIExtractor.extract` | Done (provider-independent; offline provider) | — | test_extraction |
| `ExtractionPipeline.run/compare_with_config/apply_reviews/export` | Done | — | test_extraction |
| `CollateralDataLoader.read/validate/to_pool` | Done | — | test_analytics_validation_data |
| `TransactionSnapshot.save/load/diff/apply_to_state` | Done | — | test_analytics_validation_data |
| `FinancialValidator.*` | Done | — | every engine period |
| `ContractualValidator.*` | Done | — | CLI validate; integration |
| `ReconciliationEngine.compare/identify_first_difference/generate_exception_report` | Done | — | test_analytics_validation_data |
| `TrancheAnalytics.*` (WAL, PV, IRR, DM, duration, losses) | Done | — | known-bond test; DM = spread |
| `ScenarioRunner.run_all/summary_table/deal_table` | Done | — | integration |
| `MonteCarloRunner.run` | Done (independent defaults) | — | integration (reproducibility) |
| `ReportGenerator.*` | Done | — | demo, notebooks |
