# Validation framework

Validation is layered; each layer answers a different question.

| Layer | Question | Implementation | Result (2026-12-17) |
|---|---|---|---|
| 1. Independent benchmarks | Does each calculation match a hand calculation? | `tests/benchmarks/test_independent_benchmarks.py` (13 cases, expected values derived in docstrings) | 13/13 pass |
| 2. Unit tests | Do components behave correctly at boundaries? | `tests/unit/*` | pass |
| 3. Accounting invariants | Is cash conserved and do balances roll forward every period? | `FinancialValidator.validate_period` (cash conservation, performing/defaulted par roll-forward, note roll-forward per class, non-negative balances, no overpayment), run inside every `CLOEngine.step` | pass in every period of 20 runs |
| 4. Contractual behaviour | Does the simulation obey the contract? | `ContractualValidator` (sourced values, seniority, denominators, senior-first interest, sequential principal, deferral only on deferrable classes, no reinvestment outside RP, cures only after failures, no residual while a cure is unpaid) | 64/64 MFIC, 63/63 illustrative |
| 5. Extraction cross-check | Do the configured terms match the document? | `ExtractionPipeline.compare_with_config` on SRC-001 | 31 match, 1 ambiguous (reviewed), 0 mismatch |
| 6. Built-in consistency | Do analytics agree with contract economics? | DM at par = contractual spread (no loss); IRR of a 5% annual bond = 5% | pass |
| 7. External reconciliation | Does the model agree with public transaction data? | `PUBLIC_BALANCE_REFERENCES` vs sponsor 10-K/10-Q | A-1..C $399.0m agrees (weak) |
| 8. Trustee reconciliation | Do period cash flows match trustee reports? | `ReconciliationEngine` ready | **Not performed — no public reports** |

## Tolerances

USD 0.01 absolute for conservation checks (A-002); cure bisection to USD 0.01; IRR/DM solver
tolerance 1e-12 on the rate.

## What validation does not establish

Agreement with a third-party commercial model, with the actual MFIC collateral or with
rating-agency methodologies. Line coverage (80%) measures exercise, not correctness.
