# CLO model development handbook

A study guide to the completed implementation, in twelve chunks. Each chunk: (1) concept,
(2) contract, (3) mathematics, (4) classes, (5) source paths, (6) method-by-method notes,
(7) experiments to run, (8) validation and interview questions. Indenture references are to
SRC-001 (MFIC Bethesda CLO 2 Indenture). Labs `labs/L01`–`L10` contain runnable versions of
most experiments.

---

## CLO01 — Transaction and contract

1. **Concept.** A CLO is a special-purpose issuer that buys leveraged loans and funds them with
   sequential notes. The indenture fixes the structure; the model must reproduce it exactly and
   say where each number comes from.
2. **Contract.** §2.3 (classes, spreads, deferrability, maturities), §1.1 definitions (Payment
   Date, Collection Period, Reinvestment Period, Non-Call Period), §2.7 (interest mechanics).
3. **Mathematics.** Payment Date `PD_k = Following(add_months(2025-07-23, 3k, day=23))`;
   Determination Date `= PD_k − 10 Business Days`.
4. **Classes.** `DealTerms`, `SourceReference`, `VerificationStatus`, `DealConfig`/`Sourced`,
   `FeeTerms`, `CollateralTerms`, `EventOfDefaultParTest`, `UnresolvedProvision`, `Amendment`.
5. **Source.** `src/clo_modeler/core/terms.py`, `core/provenance.py`, `data/config.py`,
   `configs/deals/mfic_bethesda_clo_2.yaml`.
6. **Methods.** `DealTerms.from_config` → `build_domain_terms` unwraps every `Sourced` value and
   records its provenance; `require(field, verified=True)` refuses missing or unverified values;
   `payment_dates()` / `determination_date()` produce the calendar; `execution_issues()` lists why
   terms cannot drive a run; `amend()` returns a new version and keeps history.
7. **Experiments.** L01; change `reinvestment_period_end` via `amend` and rerun the base scenario;
   remove a clause section in a copied YAML and watch `assert_executable` fail.
8. **Questions.** Why separate missing from unverified? Why freeze nested collections? What does
   the model do with the Class D "Senior Secured" label in the 10-K versus "Secured Deferrable"
   in the indenture? (Indenture governs; discrepancy recorded.)

## CLO02 — Corporate loan mechanics

1. **Concept.** Floating loans pay SOFR (floored) plus spread on performing par, amortize a little,
   prepay, sometimes default; recoveries arrive later and below par.
2. **Contract.** "Interest Proceeds" proviso: collections on a Defaulted Obligation are Principal
   Proceeds until they reach its principal balance.
3. **Mathematics.** `coupon = max(r, floor) + s`; `I = B·coupon·d/360`;
   `SMM = 1 − (1 − CPR)^t`, `MDR = 1 − (1 − CDR)^t`; within a period default → recovery →
   interest → scheduled → prepay.
4. **Classes.** `LoanTerms`, `LoanState`, `Loan`, `PendingRecovery`.
5. **Source.** `src/clo_modeler/collateral/loan.py`.
6. **Methods.** `coupon_rate`, `accrue_interest` (pure), `calculate_scheduled_principal` (scaled
   instalments, bullet at maturity), `apply_prepayment` (capped), `apply_default` (moves par to
   the defaulted bucket and schedules recovery), `process_recoveries` / `receive_recovery`
   (cash + realized loss), `liquidate`, `project_period` (applies the ordering).
7. **Experiments.** L02; set the lag to 6 months and find the receipt period; compare
   deterministic and stochastic modes for 200 identical loans.
8. **Questions.** Why can't a dollar be both defaulted and prepaid here? Where does accrued interest
   on defaulted loans go? (Not accrued — conservative.) What does a floor do when SOFR falls?

## CLO03 — Collateral portfolio

1. **Concept.** Pool-level cash is the sum of loan flows, classified into Interest and Principal
   Proceeds; portfolio metrics summarise risk.
2. **Contract.** "Collateral Principal Amount", "Fee Basis Amount", proceeds definitions.
3. **Mathematics.** `WAS = ΣB_i s_i / ΣB_i`, `WARF = ΣB_i RF_i / ΣB_i`, `WAL = Σt_k P_k / ΣP_k`.
4. **Classes.** `CollateralPool`, `CollateralCashflowEngine`, `PortfolioMetrics`,
   `CollateralDataLoader`, `generate_synthetic_portfolio`.
5. **Source.** `collateral/pool.py`, `collateral/engine.py`, `compliance/metrics.py`,
   `data/loaders.py`, `data/synthetic.py`.
6. **Methods.** `aggregate_cashflows` (seeded RNG per period), `calculate_par_balance(include_defaulted)`,
   `classify_proceeds`, `apply_rating_migration`, `mark_to_market`; metric methods exclude defaulted par.
7. **Experiments.** L03; load the synthetic MFIC tape and print `PortfolioMetrics.summary`;
   regenerate the tape with another seed and compare concentrations.
8. **Questions.** Why is WARF labelled illustrative? Why must the loader refuse synthetic rows
   declared VERIFIED?

## CLO04 — Tranches and liabilities

1. **Concept.** Notes accrue interest on their outstanding amount; junior deferrable classes
   capitalise unpaid interest; principal is paid by a defined sequence.
2. **Contract.** §2.3, §2.7(a) (Deferred Interest; interest on unpaid interest), §2.7(g) (ACT/360),
   §1.1 "Benchmark" (zero floor), "Note Payment Sequence", "Controlling Class".
3. **Mathematics.** `I_j = (B_j + S_j)·(max(r,0)+s_j)·d/360`.
4. **Classes.** `TrancheTerms`, `TrancheState`, `Tranche`, `CapitalStructure`,
   `TransactionAccounts`, `apply_note_payment_sequence`.
5. **Source.** `liabilities/tranche.py`, `capital_structure.py`, `accounts.py`, `payment_sequence.py`.
6. **Methods.** `record_interest_due`, `pay_interest` (caps at outstanding), `defer_interest`
   (deferrable only; capitalises), `pay_deferred_interest`, `pay_principal` (caps at principal
   excluding deferred), `controlling_class`, `outstanding_balance(classes, include_deferred)`,
   accounts that cannot be overdrawn.
7. **Experiments.** L04; compute the MFIC first-period coupons by hand (149/360) and compare with
   notebook B04.
8. **Questions.** Contractual subordination vs payment priority? Why is Deferred Interest in the OC
   denominator but excluded from the IC denominator?

## CLO05 — Portfolio compliance

1. **Concept.** Reinvestment must keep the portfolio inside Concentration Limitations and quality
   tests, or maintain/improve a failing one.
2. **Contract.** §1.1 "Concentration Limitations" (i)–(xviii), "Collateral Quality Test",
   "Weighted Average Life Test" schedule, §12.2.
3. **Mathematics.** `share_k = par_k / Collateral Principal Amount ≤ limit_k`.
4. **Classes.** `ConcentrationTests`, `EligibilityTests`/`EligibilityCriteria`,
   `CollateralQualityTests`.
5. **Source.** `compliance/concentration.py`, `eligibility.py`, `quality.py`.
6. **Methods.** `evaluate(pool, principal_cash)`, `evaluate_with_purchase(pool, candidate)`
   (pro-forma maintain-or-improve), top-obligor exception handling, `is_eligible`, quality tests
   with an explicit `wal_limit`.
7. **Experiments.** L06; propose a 20m single-obligor purchase; check the WAL test against the
   indenture schedule for April 2029 (3.85 years).
8. **Questions.** Which MFIC quality tests are not modeled and why? How does the five-obligor 3%
   exception work?

## CLO06 — Coverage tests

1. **Concept.** OC tests protect principal, IC tests protect interest; failures redirect cash.
2. **Contract.** "Adjusted Collateral Principal Amount", "Excess CCC Adjustment Amount", "CCC
   Excess", "Discount Obligation", "Overcollateralization Ratio", "Interest Coverage Ratio",
   "Required … Ratio", §5.1(g).
3. **Mathematics.** `OC = ACPA / D`; `IC = (A − B)/C`; interest-funded cure `D − A/OC_req`;
   principal-cash-funded cure `(OC_req·D − A)/(OC_req − 1)`.
4. **Classes.** `CollateralAdjustments`, `AdjustedParBreakdown`, `OCTest`, `ICTest`,
   `CoverageCalculator`, `CoverageInputs`.
5. **Source.** `coverage/adjustments.py`, `oc.py`, `ic.py`, `calculator.py`.
6. **Methods.** `ccc_excess_allocation` (lowest MV first), `defaulted_carrying_value` (lesser of
   recovery and MV; zero after 3 years), `breakdown` (lowest-category rule), `OCTest.cure_amount`,
   `CoverageCalculator.cure_amount` (bisection through the Note Payment Sequence on a copy).
7. **Experiments.** L05; benchmark 6 (92m/80m); raise CCC market prices and watch ACPA.
8. **Questions.** Why does a principal-funded cure need to be six times larger in the example?
   Why is the IC test not applicable in period 1 for MFIC?

## CLO07 — Interest waterfall

1. **Concept.** Interest Proceeds flow down a fixed priority; each clause takes what it is owed.
2. **Contract.** §11.1(a)(i) (A)–(R).
3. **Mathematics.** `paid_i = min(cash_i, due_i)`, `cash_{i+1} = cash_i − paid_i`.
4. **Classes.** `PaymentRule`, `PaymentCategory`, `WaterfallContext`, `WaterfallResult`,
   `InterestWaterfall`, `execute_rules`, `evaluate_condition`.
5. **Source.** `waterfall/rules.py`, `waterfall/priority.py`, `configs/.../waterfalls.interest`.
6. **Methods.** Amount due by category (fees from `context.fee_due`, interest from tranche state,
   cures from the calculator), conditions, pro-rata groups, trace rows.
7. **Experiments.** L07; open the B04 trace for period 1; find a diversion period in
   `severe_combined`.
8. **Questions.** Why is clause (N) an `other` rule that raises if triggered? What would change
   for a deal with a Reinvestment OC (interest diversion) test?

## CLO08 — Principal waterfall and lifecycle

1. **Concept.** Principal first backfills senior shortfalls and cures, then reinvests (RP) or
   amortizes; enforcement merges everything after acceleration.
2. **Contract.** §11.1(a)(ii), (iii); "Reinvestment Period"; §5.1, §5.2; §9.2.
3. **Mathematics.** Sequential amortization through the Note Payment Sequence.
4. **Classes.** `PrincipalWaterfall`, `EnforcementWaterfall`, `ReinvestmentManager`,
   `TransactionEvent`, `EventType`.
5. **Source.** `waterfall/priority.py`, `lifecycle/reinvestment.py`, `lifecycle/events.py`.
6. **Methods.** `is_reinvestment_period` (inclusive end, sticky termination), `build_candidate`,
   `evaluate_purchase`, `reinvest` (lots ≤ 1% of target par); controlling-class conditions.
7. **Experiments.** L08, L09; run `early_rp_end` and `optional_call`.
8. **Questions.** Is a coverage failure an Event of Default? (No.) What ends the Reinvestment
   Period? Why must an Optional Redemption pass a sufficiency test?

## CLO09 — Integrated CLO engine

1. **Concept.** `(S_{t+1}, CF_t) = F(S_t, Θ, X_t)` applied once per Payment Date.
2. **Contract.** Collection Period / Determination Date / Payment Date sequencing.
3. **Mathematics.** Cash identity: opening cash + proceeds = fees + interest + deferred repaid +
   principal + subordinated + purchases + reserve + closing cash.
4. **Classes.** `CLOEngine`, `SimulationRunner`, `TransactionState`, `PeriodCashflows`,
   `SimulationResult`.
5. **Source.** `engine/clo_engine.py`, `engine/runner.py`, `core/state.py`, `core/results.py`.
6. **Methods.** `step` (ten stages, input never mutated), `run` (until maturity/termination),
   `from_terms`, `SimulationRunner.build/run` (metadata: config hashes, provenance).
7. **Experiments.** L10; call `step` three times manually and compare with `run`.
8. **Questions.** Why copy state each step? How are first-period dates handled?

## CLO10 — Validation and reconciliation

1. **Concept.** Prove internal consistency, agreement with hand calculations and with the
   contract; reconcile with external data where it exists.
2. **Contract.** Payment priority, deferral rules, reinvestment window, cure triggers.
3. **Mathematics.** Roll-forwards: `par_{t+1} = par_t − defaults − scheduled − prepaid − sold +
   purchased`; notes: `B_{t+1} = B_t − principal − deferred repaid + deferred`.
4. **Classes.** `FinancialValidator`, `ContractualValidator`, `ReconciliationEngine`.
5. **Source.** `validation/financial.py`, `contractual.py`, `reconciliation.py`,
   `tests/benchmarks/`.
6. **Methods.** `validate_period`, `check_simulation_behaviour`, `compare`,
   `identify_first_difference`, `PUBLIC_BALANCE_REFERENCES`.
7. **Experiments.** Notebook B05; inject an error into a `PeriodCashflows` and see the check fail.
8. **Questions.** What does passing these checks *not* prove? Why is the $399.0m balance check weak?

## CLO11 — Document intelligence and data management

1. **Concept.** Extract, normalise, compare and review contractual data before it reaches a model.
2. **Contract.** Article I definitions; §2.3 table.
3. **Mathematics.** n/a — deterministic parsing; confidence 1.0 / 0.5 (ambiguous) / AI 0.6 or 0.2.
4. **Classes.** `HTMLDocumentParser`, `RegexExtractor`, `FieldRule`, `ExtractedField`,
   `AIExtractor`, `LLMProvider`, `OfflineRegexProvider`, `ExtractionPipeline`, `ReviewDecision`,
   `TransactionSnapshot`.
5. **Source.** `extraction/*.py`, `data/snapshot.py`, `scripts/fetch_sec_documents.py`.
6. **Methods.** `extract_sections` (title-line heuristic), `find_table`, `extract_defined_terms`,
   `extract`, `compare_with_config`, `apply_reviews`, snapshot `save/load/diff/apply_to_state`.
7. **Experiments.** Notebook B02; write a hallucinating provider and observe the grounding check.
8. **Questions.** Why can't confidence alone promote a value to verified? How does a trustee
   report update the model without changing the contract?

## CLO12 — Projections and security analytics

1. **Concept.** Turn tranche cash flows into investor metrics across scenarios.
2. **Contract.** Interest Accrual Periods (ACT/360) used for discount margin.
3. **Mathematics.** `PV = ΣCF_k/(1+y)^{t_k}`; IRR via Brent; `DF_k = Π 1/(1+(r_j+DM)·dcf_j)`;
   `WAL = Σt P/ΣP`; modified duration `(P(y−h) − P(y+h))/(2hP)`.
4. **Classes.** `TrancheAnalytics`, `SolverResult`, `ScenarioRunner`, `MonteCarloRunner`,
   `ReportGenerator`.
5. **Source.** `analytics/*.py`.
6. **Methods.** `cashflow_table`, `irr` (bracket + sign-change diagnostics), `discount_margin`,
   `weighted_average_life(denominator)`, `principal_loss`, `first_shortfall_date`,
   `summary_table`, `deal_table`, `scenario_report`.
7. **Experiments.** Notebook B06; verify DM at par = spread; compute the IRR of a 5% annual bond.
8. **Questions.** What happens to IRR when no sign change exists? Why can IRR be non-unique for
   equity? How should WAL be reported when principal is not fully recovered?
