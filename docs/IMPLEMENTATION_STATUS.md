# Implementation status

Last updated: 2026-12-17 (branch `feature/complete-clo-engine`). Keep this file current so a new
session can resume without repeating work.

## Summary

| Area | Implemented | Executed | Tested | Independently validated | Contractually verified |
|---|---|---|---|---|---|
| Core (terms, state, scenario, results, calendars) | Yes | Yes | Yes | Day counts / conversions by hand | Dates and schedule vs §1.1 |
| Collateral (loan, pool, engine) | Yes | Yes | Yes | Benchmarks 1–3 | Proceeds classification vs §1.1 |
| Liabilities (tranche, structure, accounts, NPS) | Yes | Yes | Yes | Benchmarks 4–5 | §2.3, §2.7, NPS |
| Compliance (metrics, concentration, eligibility, quality) | Yes | Yes | Yes | Benchmark 3 | Concentration thresholds; WAL schedule |
| Coverage (ACPA, OC, IC, cures) | Yes | Yes | Yes | Benchmarks 5–7, ACPA tests | ACPA, CCC Excess, ratios, thresholds |
| Waterfalls (interest, principal, enforcement) | Yes | Yes | Yes | Benchmarks 4, 7–10 | §11.1(a)(i)–(iii) transcribed |
| Lifecycle (RP, reinvestment, EoD, redemption, maturity) | Yes | Yes | Yes | Benchmarks 9–10 | RP, §5.1(a),(g), §9.2(b) |
| Engine / runner / CLI | Yes | Yes | Yes | Full-life benchmark; MFIC first coupon | — |
| Extraction (parser, regex, AI interface, pipeline) | Yes | Yes (real indenture) | Yes | 31/32 match config, 1 ambiguous | — |
| Data (config, loader, synthetic, snapshot) | Yes | Yes | Yes | — | — |
| Validation (financial, contractual, reconciliation) | Yes | Yes | Yes | — | — |
| Analytics (tranche metrics, scenarios, MC, reporting) | Yes | Yes | Yes | IRR/PV/duration on a known bond; DM = spread | — |
| Notebooks B01–B06 | Yes | Yes (stored executed) | Structure/outputs tested | — | — |
| Labs L01–L10 | Yes | Yes | Executed in tests | Self-checking | — |

## Test evidence (2026-12-17)

| Suite | Tests | Result | Line+branch coverage of `clo_modeler` |
|---|---|---|---|
| All | 272 collected | 271 passed, 1 skipped (trustee-report regression: no public data) | 80% |
| `-m financial` | 59 | passed | 71% |
| `-m infrastructure` | 206 | passed | 43% |
| `-m integration` | 9 | passed | 65% |
| Independent benchmarks (`tests/benchmarks`) | 13 | passed | — |

Some tests carry two markers. Coverage is not evidence of financial correctness.
`ruff check .` clean; `mypy` (strict options in `pyproject.toml`) clean on 59 source files.

## Financial validation results

* Accounting invariants: pass in every period of 20 runs (10 scenarios × 2 deals).
* Contractual checks: 64/64 (MFIC), 63/63 (illustrative).
* External balance check: A-1..C = $399.0m at 2025-12-31 and 2026-09-30 — agrees (weak).
* Trustee-report reconciliation: **not performed** (no public reports).

## Remaining placeholders / unsupported features

No public method is a placeholder (`tests/unit/test_unimplemented_markers.py`). Contractual features
intentionally unsupported are listed in the deal config `unresolved_provisions` (19) and in
`TRANSACTION_SPECIFICATION.md` §15. Clauses depending on them (S&P rating confirmation, Special
Redemption) are gated by conditions that are false under documented assumptions and **raise** if
triggered.

## Next steps (if resumed)

1. Ingest a real trustee report if one becomes available; reconcile with `ReconciliationEngine`.
2. Model the Administrative Expense Cap carry-forward and Refinancing / Re-Pricing.
3. Add a correlated-default (one-factor) Monte Carlo.
4. Holiday calendar for Business Days.
