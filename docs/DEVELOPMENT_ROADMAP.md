# Development roadmap

Each phase lists dependencies, methods to implement (see METHOD_REGISTRY.md), lab
exercises and acceptance criteria. A phase is complete only when its acceptance criteria
are met and its methods are `VALIDATED`.

## Phase 0 — Repository infrastructure ✅
- **Delivered:** package skeleton, configs, labs, notebooks, docs, tests, CI, VS Code.
- **Acceptance:** package imports; infrastructure tests and Ruff pass; financial methods
  raise `FinancialLogicNotImplementedError`.

## Phase 1 — Read the MFIC indenture and configure transaction terms
- **Depends on:** SRC-001 retrieved (manually or `scripts/fetch_sec_documents.py`).
- **Methods:** `DealTerms.from_config`; extend `DealConfig` schema as the document requires.
- **Labs:** L01; notebook B01.
- **Acceptance:** TRANSACTION_SPECIFICATION.md sections 1–14 populated or explicitly TBD,
  every populated field with a section reference; deal YAML updated with `status: verified`
  only where read directly; issuer name and closing date confirmed or corrected.

## Phase 2 — Loan terms, loan state and floating-rate collateral cash flows
- **Depends on:** Phase 1 (day count, proceeds definitions, Defaulted Obligation definition).
- **Methods:** `Loan.coupon_rate`, `accrue_interest`, `calculate_scheduled_principal`,
  `apply_prepayment`, `apply_default`, `receive_recovery`, `project_period`;
  `CollateralPool.calculate_par_balance`, `aggregate_cashflows`;
  `CollateralCashflowEngine.project_period`; `CollateralDataLoader.*`; year-fraction helper.
- **Labs:** L02, L03.
- **Acceptance:** hand-computed single-loan examples match; par roll-forward ties for a
  synthetic pool; CPR/CDR conversion documented in ASSUMPTIONS.md.

## Phase 3 — Tranche terms, tranche state and payment accounting
- **Depends on:** Phase 1 capital structure and note interest terms.
- **Methods:** `Tranche.accrue_interest`, `pay_interest`, `pay_principal`;
  `TransactionAccounts.*`; float-vs-Decimal decision (A-001).
- **Labs:** L04.
- **Acceptance:** interest due matches hand calculation; payments never exceed amounts due
  or cash available; account ledger conserves cash.

## Phase 4 — Collateral adjustments and coverage tests
- **Depends on:** Phases 2–3; indenture OC/IC and quality-test definitions.
- **Methods:** `CollateralAdjustments.*`, `OCTest.*`, `ICTest.*`,
  `CapitalStructure.outstanding_balance`, `PortfolioMetrics.*`, `ConcentrationTests.evaluate`,
  `CollateralQualityTests.evaluate`.
- **Labs:** L05, L06.
- **Acceptance:** worked examples per definition; TBD thresholds produce `passed=None`.

## Phase 5 — Contractual interest and principal waterfalls
- **Depends on:** Phase 4; Priority of Payments transcribed as `PaymentRule` lists.
- **Methods:** `CollateralCashflowEngine.classify_proceeds`, `InterestWaterfall.execute`,
  `PrincipalWaterfall.execute`, `PeriodCashflows.total_sources/total_uses`.
- **Labs:** L07, L08.
- **Acceptance:** cash conserved every period; clause order matches indenture line by line;
  coverage-test failure diverts cash as specified.

## Phase 6 — Reinvestment, deferral and transaction lifecycle
- **Methods:** `ReinvestmentManager.*`, `Tranche.defer_interest`, `EligibilityTests.*`,
  `ConcentrationTests.evaluate_with_purchase`, `EnforcementWaterfall.execute`.
- **Labs:** L09.
- **Acceptance:** reinvestment stops at the correct date/trigger; deferred interest
  capitalises and is repaid per the indenture.

## Phase 7 — Integrate the transaction engine
- **Methods:** `TransactionState.copy`, `CLOEngine.step`, `CLOEngine.run`,
  `SimulationRunner.*`, `SimulationResult.tranche_cashflows`.
- **Labs:** L10; notebook B04.
- **Acceptance:** full synthetic run terminates; inputs not mutated; per-period validators pass.

## Phase 8 — Independent financial and contractual validation
- **Methods:** `FinancialValidator.*`, `ContractualValidator.*`, `ReconciliationEngine.*`.
- **Notebook:** B05.
- **Acceptance:** each validator detects a deliberately injected error; reconciliation
  against a trustee report if one has been obtained (otherwise documented as blocked).

## Phase 9 — Document extraction and recurring data updates
- **Methods:** `HTMLDocumentParser.*`, `RegexExtractor.*`, `TransactionSnapshot.*`;
  decide whether `AIExtractor` is used at all.
- **Notebook:** B02.
- **Acceptance:** extracted candidates match the manual specification; snapshots versioned
  with hashes; a new trustee report can be ingested reproducibly.

## Phase 10 — Scenarios, security analytics and reporting
- **Methods:** `TrancheAnalytics.*`, `ScenarioRunner.*`, `ReportGenerator.*`,
  `SimulationResult.to_frame`.
- **Notebook:** B06.
- **Acceptance:** baseline and stress scenarios documented in ASSUMPTIONS.md; analytics pass
  textbook sanity checks (par FRN → DM = spread); reports carry provenance headers.
