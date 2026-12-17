# Changelog

All notable changes are recorded here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.1.0] — 2026-12-17

### Added
- Verified MFIC Bethesda CLO 2 configuration (84 values with indenture sections; 19 unresolved
  provisions) and a fully specified illustrative CLO; 11 scenarios; synthetic loan tapes.
- Complete financial implementation: calendars and day counts, loans with documented event
  ordering, pool, tranches with deferral, accounts, Note Payment Sequence, ACPA per definition,
  OC/IC tests with pro-forma cures, rule-driven interest/principal/enforcement waterfalls with
  audit traces, reinvestment, Events of Default, Optional Redemption, Stated Maturity.
- Integrated `CLOEngine`, `SimulationRunner`, CLI (`run`, `demo`, `validate`, `extract`).
- Extraction pipeline (HTML parser, regex extractor, provider-independent AI extractor, review
  gate), loan-tape loader, snapshots, reconciliation engine, analytics (WAL/IRR/DM/duration),
  scenario runner, Monte Carlo, report generator.
- 271 tests incl. 13 independent benchmarks; executed notebooks B01–B06; self-checking labs
  L01–L10; documentation set (executive summary, technical walkthrough, handbook, role mapping).

### Changed
- `DealTerms` extended (tests, fees, collateral terms, rules, versioning); `CheckOutcome` gained
  margin/source/data; accounts refuse overdrafts; notebooks are committed executed.

## [0.0.1] — 2026-12-16

### Added
- Repository initialization: `src`-layout package `clo_modeler`, `pyproject.toml`,
  optional dependency groups, virtual environment instructions.
- Class interfaces and method signatures for core, collateral, liabilities, compliance,
  coverage, waterfall, lifecycle, engine, extraction, data, validation and analytics.
  Financial methods raise `FinancialLogicNotImplementedError`.
- Pydantic deal/scenario config schemas with safe YAML loading; MFIC Bethesda CLO 2
  deal template (all contractual values TBD).
- Labs L01–L10, notebook templates B01–B06, documentation set under `docs/`.
- Infrastructure tests, skipped financial test inventory, CI workflow, pre-commit, VS Code config.
