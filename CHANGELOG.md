# Changelog

All notable changes are recorded here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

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
