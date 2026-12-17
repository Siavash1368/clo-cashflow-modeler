# Capability mapping — Senior Data Management Professional, Cashflow Modeler (Securitized Products)

This maps capabilities demonstrated by a **personal, independent project** to responsibilities
typical of a securitized-products cash flow modeling and data management role. It is not
affiliated with Bloomberg, does not reproduce any proprietary system, and is not evidence of
employment or transaction execution experience. The project was built with substantial AI
assistance; the evidence column points to inspectable artefacts.

| Responsibility | Demonstrated capability | Evidence |
|---|---|---|
| Legal document interpretation | Read the MFIC Bethesda CLO 2 indenture; 84 contractual values transcribed with section references; definitions such as Adjusted Collateral Principal Amount, CCC Excess, Interest Coverage Ratio implemented as written; 19 unmodeled provisions listed with treatment | `docs/TRANSACTION_SPECIFICATION.md`, `configs/deals/mfic_bethesda_clo_2.yaml`, notebook B01 |
| Python cash flow modeling | Object model for loans, pool, tranches, accounts, coverage tests, waterfalls, reinvestment and lifecycle; `engine.step(state, terms, scenario)` | `src/clo_modeler/`, notebook B04, labs L02–L10 |
| CLO waterfall development | All §11.1 interest (18), principal (21) and enforcement (18) clauses as data with conditions, pro-forma coverage cures through the Note Payment Sequence, controlling-class logic, deferral | `waterfall/`, `coverage/calculator.py`, `tests/benchmarks/` |
| Financial data extraction | HTML parsing, defined-term splitting, typed regex extraction, table parsing; 31/32 terms match the verified config, 1 flagged ambiguous; optional grounded AI path | `extraction/`, notebook B02, `data/reference/` |
| Structured data management | Provenance on every value (verified / unverified / proxy / synthetic / assumption); Pydantic schemas; loan-tape loader with validation; CSV/Parquet outputs; data dictionary | `data/`, `core/provenance.py`, `docs/DATA_DICTIONARY.md` |
| Model maintenance | Immutable versioned terms with `amend()` history; config-driven deals; changelog; method registry; implementation status | `core/terms.py`, `docs/METHOD_REGISTRY.md`, `CHANGELOG.md` |
| Transaction snapshot updates | Hash-versioned snapshots, field-level diffs, applying a new report to the state without changing contractual terms, projection continuing from it | `data/snapshot.py`, tests |
| Periodic cash flow projections | Ten-scenario runs for two deals; tranche cash flows, balances, coverage evolution, WAL/IRR/DM | `analytics/`, notebook B06, `reports/` |
| Quality assurance | 271 tests incl. 13 hand-calculated benchmarks; per-period invariants; contractual-behaviour checks; lint and strict typing in CI | `tests/`, `.github/workflows/ci.yml`, notebook B05 |
| Financial reconciliation | Generic reconciliation engine (alignment, tolerances, first-difference); external balance check against sponsor filings; explicit statement that trustee reconciliation is impossible without data | `validation/reconciliation.py`, `docs/VALIDATION_FRAMEWORK.md` |
| Automation | CLI (`run`, `demo`, `validate`, `extract`), notebook builder/executor, SEC retrieval script, CI | `cli.py`, `scripts/` |

Out of scope: credit rating assignment; proprietary agency models; production deployment.
