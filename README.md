# CLO Cash Flow Modeler

**A modular Python framework for CLO transaction modeling, contractual document extraction,
collateral analytics, payment waterfall simulation, financial validation and security-level
cash flow projections** — applied to a real, publicly filed transaction: **MFIC Bethesda CLO 2
LLC** (closed 2025-02-24, $529.6m of notes).

| | |
|---|---|
| Transaction structure | Verified against the executed indenture (SEC EDGAR exhibit 4.1): 84 contractual values, each with a section reference |
| Collateral | **Synthetic** middle-market loan tape (the actual holdings and trustee reports are not public) |
| Engine | `(S_{t+1}, CF_t) = F(S_t, Θ, X_t)` — rule-driven interest / principal / enforcement waterfalls with audit traces |
| Validation | 13 independent hand-calculated benchmarks; cash conservation and roll-forwards checked every period; 271 automated tests |
| Status | Personal portfolio project. Not a production system, not affiliated with Bloomberg, MFIC or any transaction party |

![Capital structure](reports/figures/mfic_bethesda_clo_2/capital_structure.png)
![OC ratios under severe stress](reports/figures/mfic_bethesda_clo_2/oc_ratios_stress.png)
![Secured note balances, base case](reports/figures/mfic_bethesda_clo_2/tranche_balances.png)

## 1. Business problem

A cash flow model of a securitization has to (1) encode a 300-page legal document faithfully,
(2) project collateral cash flows under assumptions, (3) run them through the contractual
priority of payments period by period, and (4) be maintained as new data (trustee reports,
amendments) arrives. Errors usually come from the seams: a misread definition, an untraced
clause, a silently defaulted parameter, or cash that is created or lost between steps. This
project is built around those seams: every contractual value is sourced, every clause is data,
every period is reconciled.

## 2. Transaction case study — MFIC Bethesda CLO 2 LLC

Middle-market CLO issued by an indirect subsidiary of MidCap Financial Investment Corporation
(a BDC), which manages the collateral for a **0.00% management fee** and retained the Class D and
Subordinated Notes.

| Class | Principal | Coupon | Deferrable | OC / IC test |
|---|---|---|---|---|
| A-1 | $304.5m | 3M Term SOFR + 1.48% | No | A/B: 137.1% / 120.0% |
| A-2 | $21.0m | + 1.70% | No | (A/B group) |
| B | $31.5m | + 1.85% | No | (A/B group) |
| C | $42.0m | + 2.30% | Yes | 123.6% / 115.0% |
| D | $31.5m | + 3.75% | Yes | 116.0% / 110.0% |
| Subordinated | $99.1m | residual | — | — |

Quarterly Payment Dates on the 23rd (from July 2025), Reinvestment Period through the April 2029
Payment Date, Non-Call Period to 2027-02-24, Stated Maturity January 2037. Full specification:
[docs/TRANSACTION_SPECIFICATION.md](docs/TRANSACTION_SPECIFICATION.md); sources and hashes:
[docs/SOURCE_REGISTER.md](docs/SOURCE_REGISTER.md).

## 3. End-to-end workflow

```mermaid
flowchart LR
    SEC[SEC EDGAR filings<br/>indenture, CMA, 10-K/10-Q] --> EX[extraction<br/>HTML parser, regex, optional AI]
    EX -->|candidates + review gate| CFG[configs/deals/*.yaml<br/>Sourced values]
    CFG --> TERMS[DealTerms Θ<br/>immutable contract]
    TAPE[loan tape / snapshot] --> STATE[TransactionState S_t]
    SCN[configs/scenarios/*.yaml] --> X[ScenarioAssumptions X_t]
    TERMS --> ENG[CLOEngine.step]
    STATE --> ENG
    X --> ENG
    ENG --> CF[PeriodCashflows CF_t<br/>+ audit trace + validation]
    ENG --> STATE
    CF --> AN[TrancheAnalytics / ScenarioRunner]
    AN --> REP[reports/ tables, charts, HTML]
```

## 4. Architecture

```mermaid
flowchart TB
    subgraph core
      DT[DealTerms] --- TS[TransactionState] --- SA[ScenarioAssumptions] --- PC[PeriodCashflows / SimulationResult]
    end
    subgraph collateral
      L[Loan = LoanTerms + LoanState] --> P[CollateralPool] --> CE[CollateralCashflowEngine]
    end
    subgraph liabilities
      T[Tranche = TrancheTerms + TrancheState] --> CS[CapitalStructure]
      AC[TransactionAccounts]
      NPS[Note Payment Sequence]
    end
    subgraph coverage_compliance[coverage + compliance]
      ADJ[CollateralAdjustments] --> OC[OCTest / ICTest] --> CC[CoverageCalculator<br/>pro-forma cures]
      PM[PortfolioMetrics] --> CT[Concentration / Eligibility / Quality]
    end
    subgraph waterfall
      PR[PaymentRule data] --> IW[Interest / Principal / Enforcement waterfalls]
    end
    RM[ReinvestmentManager] --> ENG
    ENG[engine.CLOEngine] --> CE & CC & IW & RM & FV[validation.FinancialValidator]
```

Composition over inheritance throughout: immutable terms, mutable state, scenario inputs,
calculation components, orchestration, results and validation are separate objects. Details:
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/TECHNICAL_WALKTHROUGH.md](docs/TECHNICAL_WALKTHROUGH.md).

## 5. Financial modeling capabilities

* **Loans** — fixed/floating coupons with SOFR floors, ACT/360 · 30/360 · ACT/365 · ACT/ACT,
  amortization schedules, bullets, prepayment (SMM), default (MDR), recovery rate and lag,
  realized-loss accounting, CCC migration, deterministic or seeded stochastic defaults.
* **Liabilities** — floating notes with zero Benchmark floor, interest on unpaid interest,
  Deferred Interest capitalisation on deferrable classes, bond factors, controlling class,
  the indenture's Note Payment Sequence.
* **Coverage** — Adjusted Collateral Principal Amount per the MFIC definition (defaulted
  obligations at the lesser of recovery value and market value, zero after three years; Discount
  and Long-Dated Obligations; CCC Excess with lowest-market-value selection), OC/IC ratios with
  margins, breach amounts and **pro-forma cure amounts solved through the Note Payment Sequence**.
* **Waterfalls** — all 18 interest, 21 principal and 18 enforcement clauses of §11.1 transcribed
  as `PaymentRule` records with conditions (`coverage_fail:A/B`, `controlling_class:C`,
  `in_reinvestment_period`, …) and a per-clause audit trace.
* **Lifecycle** — Reinvestment Period (inclusive end, early termination), reinvestment subject to
  eligibility and Concentration Limitations (maintain-or-improve), Events of Default (§5.1(a)
  interest non-payment, §5.1(g) par test), acceleration, Optional Redemption feasibility test,
  Stated Maturity liquidation.
* **Analytics** — WAL, PV, IRR, discount margin, modified duration, principal loss, deferral,
  first shortfall date, redemption date; deal-level scenario comparison; Monte Carlo extension.

## 6. Document extraction and data management

* `HTMLDocumentParser` (sections, tables, quote normalisation), `RegexExtractor` (defined-term
  splitting + definition-scoped typed patterns), capital-structure table parser.
* On the real indenture the deterministic pipeline extracts 32 terms; **31 match the verified
  configuration and 1 is flagged ambiguous** (the management fee definition contains both 0.00%
  and 0.10%) — no mismatches.
* `AIExtractor` is provider-independent (`complete(prompt) -> str`), grounds every answer against
  the document and never marks a value verified; an offline deterministic provider demonstrates
  the path without credentials. A `ReviewDecision` gate is the only way to `verified`.
* `CollateralDataLoader` validates loan tapes (schema, ranges, duplicates, provenance — synthetic
  rows can never load as verified). `TransactionSnapshot` versions balances with a content hash,
  diffs snapshots and updates the projection state without touching contractual terms.
* Outputs in CSV and Parquet; schema in [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

## 7. Scenario analysis (MFIC structure, synthetic collateral)

| Scenario | Cum. defaults | Interest diverted | Sub. distributions | A-1 / D principal loss |
|---|---|---|---|---|
| base (15% CPR, 2% CDR, 60% RR) | 12.0% | 0.0m | 210.9m | 0% / 0% |
| high_default (6% CDR) | 33.9% | 23.1m | 145.5m | 0% / 0% |
| low_recovery (35% RR) | 11.8% | 0.7m | 190.7m | 0% / 0% |
| severe_combined (12% CDR yrs 2–3, 35% RR) | 27.9% | 44.4m | 86.9m | 0% / 0% |
| early_rp_end | 8.5% | 0.0m | 182.1m | 0% / 0% |
| optional_call (Apr 2027) | 4.2% | 0.0m | 126.0m | 0% / 0% |

Scenario values are analytical assumptions, not forecasts or rating-agency stresses. Full
tables and charts: [reports/scenarios/mfic_bethesda_clo_2/REPORT.md](reports/scenarios/mfic_bethesda_clo_2/REPORT.md).

## 8. Validation and reconciliation

| Layer | Evidence |
|---|---|
| Independent benchmarks | `tests/benchmarks/` — one loan, performing/defaulted loans, portfolio metrics, two-tranche interest waterfall, deferral, passing/failing OC with cure algebra, interest diversion, principal waterfall, reinvestment, enforcement, full life to maturity |
| Accounting invariants (every period) | cash conservation, performing and defaulted par roll-forwards, note roll-forwards, non-negative balances, no overpayment — pass in every period of all 20 scenario runs |
| Contractual behaviour | 64/64 (MFIC) and 63/63 (illustrative) checks: sourced values, class ordering, test denominators, senior-first payment, deferral only on deferrable classes, no reinvestment outside the RP, cures only after failures |
| Built-in consistency | discount margin at par equals each note's contractual spread when no loss occurs |
| External | sponsor filings report A-1..C outstanding of $399.0m at 2025-12-31 and 2026-09-30; the model agrees (a weak check — no principal is due during the RP). **No trustee report is public, so period-level cash-flow reconciliation could not be performed.** |

Passing these checks establishes internal consistency and agreement with hand calculations — not
agreement with a third-party commercial model. See [docs/VALIDATION_FRAMEWORK.md](docs/VALIDATION_FRAMEWORK.md).

## 9. Installation

```powershell
git clone https://github.com/Siavash1368/clo-cashflow-modeler.git
cd clo-cashflow-modeler
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[all]"
```

Python 3.11+ (developed on 3.12).

## 10. Quick start

```powershell
python -m clo_modeler run --deal configs/deals/mfic_bethesda_clo_2.yaml --scenario configs/scenarios/base.yaml
python -m clo_modeler demo        # 10 scenarios x 2 deals, reports/ tables + charts + HTML
python -m clo_modeler validate    # contractual + behavioural checks
python -m pytest                  # 271 tests
```

Optional — retrieve the SEC documents (needs `SEC_USER_AGENT` in `.env`, see `.env.example`) and
re-run extraction against the real indenture:

```powershell
python scripts/fetch_sec_documents.py --download
python -m clo_modeler extract
```

## 11. Notebooks and labs

| Notebook | Content |
|---|---|
| [B01](notebooks/B01_Indenture_Reverse_Engineering.ipynb) | Source identification, terms, capital structure, schedules, tests, waterfall as data, unresolved provisions |
| [B02](notebooks/B02_Document_Extraction.ipynb) | Parsing, regex extraction, normalisation, config comparison, AI path, review gate |
| [B03](notebooks/B03_Collateral_and_Compliance.ipynb) | Loan math by hand, defaults/recoveries, metrics, Concentration Limitations, eligibility |
| [B04](notebooks/B04_CLO_Cashflow_Engine.ipynb) | `engine.step`, coverage tests, waterfall traces, full projection, reinvestment, diversion |
| [B05](notebooks/B05_Validation_and_Reconciliation.ipynb) | Benchmarks, invariants, contractual checks, sensitivities, external reconciliation |
| [B06](notebooks/B06_Projections_and_Reporting.ipynb) | Scenarios, tranche analytics, charts, Monte Carlo, exports |

Notebooks are generated by `scripts/build_notebooks.py` and stored executed. Ten study labs
(`labs/L01`–`L10`) rebuild the engine class by class; each runs as a script and checks its own
expected outputs.

## 12. Repository structure

```text
src/clo_modeler/   core, collateral, liabilities, compliance, coverage, waterfall, lifecycle,
                   engine, extraction, data, validation, analytics, cli
configs/           deals (MFIC transaction-specific, illustrative) and 11 scenarios
data/              synthetic tapes (tracked), extracted reference terms; raw SEC files (ignored)
notebooks/ labs/   analysis and study material
tests/             unit, benchmarks, integration, regression
reports/           representative generated outputs
docs/              specification, architecture, validation, handbook, role mapping
scripts/           SEC retrieval, notebook builder, synthetic data, demo
```

## 13. Testing

```powershell
python -m pytest -m financial      # financial behaviour vs independent expectations
python -m pytest -m integration    # full-deal runs
python -m pytest --cov=clo_modeler
python -m ruff check . ; python -m mypy
```

Coverage is reported separately for infrastructure and financial tests in
[docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md); line coverage is not evidence of
financial correctness.

## 14. Limitations and disclosures

* **Synthetic collateral.** Results describe the verified MFIC structure applied to a synthetic
  pool; they are not projections of the actual transaction.
* **Not modeled:** matrix-based Collateral Quality Tests (Fitch / S&P CDO Monitor), agency recovery
  tables, ramp-up, Refinancing/Re-Pricing, Special/Tax/Clean-Up redemptions, Contributions,
  revolving assets, holiday calendars and other items listed in the configuration's
  `unresolved_provisions`.
* **No trustee-report reconciliation** (none public). No rating assignment.
* **AI-assisted development.** The code, tests and documentation were written with substantial
  assistance from an AI coding agent (Anthropic Claude Code) under the author's direction.
  Contractual values were read from the indenture and cross-checked by the extraction pipeline;
  behaviour is evidenced by the tests and benchmarks above. The project does not represent
  professional transaction execution experience or knowledge of any proprietary system.
* **License:** no open-source license has been chosen; all rights reserved (see `LICENSE`). SEC
  filings referenced here are not redistributed.

## 15. References

* Indenture, MFIC Bethesda CLO 2 LLC, dated February 24, 2025 (SEC EDGAR, CIK 1278752, accession
  0000950170-25-069131, exhibit 4.1) and exhibits 10.1–10.3.
* MidCap Financial Investment Corporation, Form 10-K (FY2025) and Form 10-Q (Q3 2026).
* Documentation: [Executive summary](docs/EXECUTIVE_SUMMARY.md) ·
  [Technical walkthrough](docs/TECHNICAL_WALKTHROUGH.md) ·
  [Model development handbook](docs/CLO_MODEL_DEVELOPMENT_HANDBOOK.md) ·
  [Role mapping](docs/BLOOMBERG_ROLE_MAPPING.md) · [Implementation status](docs/IMPLEMENTATION_STATUS.md)
