# Contributing

This is a personal, incremental learning project. The conventions below keep it auditable.

## Principles

1. **Document first.** No contractual value enters code or config without an indenture
   section reference (docs/TRANSACTION_SPECIFICATION.md). Unknown = `None` / `TBD`.
2. **No silent placeholders.** Unimplemented financial logic raises
   `clo_modeler.exceptions.not_implemented(...)`. Never return `0.0` as a stand-in.
3. **Terms ≠ state ≠ assumptions.** Immutable contractual terms, mutable transaction state
   and analyst scenario assumptions live in separate objects.
4. **Provenance.** Data is labelled verified / unverified / proxy / synthetic / assumption.
5. **Tests prove something.** Financial tests use independently computed expectations.
   Infrastructure tests are marked `infrastructure`.

## Units

Currency in USD `float`; rates as decimals (0.0525); spreads in basis points (150);
ratios as decimals (1.25). See `clo_modeler/core/conventions.py`.

## Workflow

```powershell
python -m ruff check .
```

```powershell
python -m ruff format .
```

```powershell
python -m mypy
```

```powershell
python -m pytest
```

Optional: `pre-commit install` to run hooks automatically.

## Commits

Conventional commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`, `refactor:`).
When a method moves to IMPLEMENTED, update docs/METHOD_REGISTRY.md in the same commit.

## Data

Never commit `.env`, downloaded filings under `data/raw/`, derived data, or generated
reports. Check redistribution terms before adding any real data as a fixture.
