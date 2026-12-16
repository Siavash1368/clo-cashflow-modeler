# clo-cashflow-modeler

> **Status: UNDER DEVELOPMENT — repository infrastructure only.**
> No financial functionality is complete. Every substantive financial method raises
> `FinancialLogicNotImplementedError` until it is implemented and validated.

A document-driven CLO cash flow modeling and data management system, built incrementally
around one real transaction: **MFIC Bethesda CLO 2 LLC**.

## Motivation

CLO cash flows are defined by legal documents, not by a generic formula. Modeling one
correctly means reading the indenture, translating each definition and priority of
payments into code, keeping every number traceable to its source, and proving the result
with independent validation. This project practises that end-to-end discipline on a
single, publicly documented transaction.

## Role relevance

The project is designed to exercise the responsibilities of a securitized-products
cash flow modeler / data management role (e.g. Bloomberg's *Senior Data Management
Professional — Cashflow Modeler — Securitized Products*): reverse-engineering transaction
documents, Python cash flow modeling, model maintenance, automated document extraction,
data quality, validation and debugging, and monthly projections. See
[docs/BLOOMBERG_ROLE_MAPPING.md](docs/BLOOMBERG_ROLE_MAPPING.md) — every item there is
marked *planned* or *completed*; today all are planned.

This is an independent educational portfolio project. It is not affiliated with, endorsed
by, or a reproduction of Bloomberg or any proprietary software.

## Transaction

| Item | Value | Verification |
|---|---|---|
| Issuer | MFIC Bethesda CLO 2 LLC | From project brief — **unverified** |
| Closing date | 24 February 2025 | From project brief — **unverified** |
| Primary source | Indenture, EDGAR exhibit 4.1 (SRC-001) | Not yet retrieved |
| Collateral schedule | — | **Not obtained** |
| Trustee reports | — | **Not obtained** |

Sponsor-level disclosure (SRC-003) is a *proxy* and is never presented as transaction-level
collateral. See [docs/SOURCE_REGISTER.md](docs/SOURCE_REGISTER.md).

## Intended architecture

```
Next State, Period Cashflows = Engine(Current State, Deal Terms, Scenario Inputs)
```

```mermaid
flowchart LR
    subgraph Sources
        IND[Indenture & exhibits<br/>EDGAR]
        TR[Trustee reports<br/>not obtained]
        TAPE[Loan tape<br/>not obtained]
    end
    subgraph Data
        EXT[extraction<br/>HTML / regex / AI-optional]
        CFG[configs/deals<br/>DealConfig]
        LOAD[data<br/>loaders & snapshots]
    end
    subgraph Model
        TERMS[core.DealTerms<br/>immutable]
        STATE[core.TransactionState<br/>mutable]
        SCEN[core.ScenarioAssumptions]
        COLL[collateral]
        LIAB[liabilities]
        COV[coverage OC/IC]
        COMP[compliance]
        WF[waterfall]
        LIFE[lifecycle]
        ENG[engine.CLOEngine]
    end
    subgraph Assurance
        VAL[validation]
        AN[analytics & reports]
    end
    IND --> EXT --> CFG --> TERMS
    TAPE --> LOAD --> STATE
    TR --> LOAD
    TERMS --> ENG
    STATE --> ENG
    SCEN --> ENG
    ENG --- COLL & LIAB & COV & COMP & WF & LIFE
    ENG --> VAL
    TR --> VAL
    ENG --> AN
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Installation

Requires Python 3.12 (3.11+ supported). On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
python -m pip install -e ".[dev]"
```

Optional groups: `extraction` (requests, BeautifulSoup, lxml, PyMuPDF), `data` (DuckDB,
openpyxl), `reporting` (matplotlib), or everything with `".[all]"`.
`requirements.txt` / `requirements-dev.txt` are thin wrappers around `pyproject.toml`.

## Repository navigation

| Path | Contents |
|---|---|
| `src/clo_modeler/` | The package (class interfaces; financial logic NOT STARTED) |
| `labs/` | `# %%` interactive labs, one per component (L01–L10) |
| `notebooks/` | Analytical demonstration templates (B01–B06) |
| `configs/` | Deal and scenario YAML templates (TBD values = `null`) |
| `data/` | Raw / extracted / processed data (raw & derived are git-ignored) |
| `docs/` | Plan, architecture, class & method registries, specification, sources |
| `tests/` | Unit / integration / regression tests |
| `scripts/` | Smoke import, optional EDGAR fetcher |
| `reports/` | Generated outputs (git-ignored) |

## Development workflow

1. Pick the next `NOT STARTED` method in [docs/METHOD_REGISTRY.md](docs/METHOD_REGISTRY.md).
2. Read the governing indenture provision; record it in
   [docs/TRANSACTION_SPECIFICATION.md](docs/TRANSACTION_SPECIFICATION.md).
3. Work through the matching lab in `labs/` (VS Code → *Run Cell*).
4. Implement the method in `src/clo_modeler/`, replacing `raise not_implemented(...)`.
5. Replace the skipped test with a real one using an independently computed expectation.
6. Update the registry status and [docs/LEARNING_LOG.md](docs/LEARNING_LOG.md).
7. `ruff check .`, `ruff format .`, `mypy`, `pytest` — then commit.

## Current implementation status

| Area | Status |
|---|---|
| Repository, packaging, CI, VS Code, tests | Done (infrastructure) |
| Config schemas & safe YAML loading | Done (infrastructure) |
| Container/ordering helpers (pool, capital structure) | Done (infrastructure) |
| Transaction specification (indenture read) | **NOT STARTED** — first task |
| Collateral, liabilities, coverage, compliance, waterfalls | **NOT STARTED** |
| Engine, validation, extraction, analytics | **NOT STARTED** |

## Limitations

- No contractual term has yet been verified against the indenture.
- No loan-level collateral data and no trustee reports have been obtained; any collateral
  used before then will be clearly labelled *synthetic* or *proxy*.
- Currency is represented as `float` provisionally (docs/ASSUMPTIONS.md A-001).
- No credit-rating assignment is in scope.

## Reproducibility

- Dependencies are declared once, in `pyproject.toml`; `.python-version` pins 3.12.
- Configs are validated by Pydantic schemas; source documents are fetched only by
  `scripts/fetch_sec_documents.py`, which records SHA-256 hashes in `data/raw/manifest.json`.
- Future runs will record package version and config hashes in `SimulationResult.metadata`.

## Disclaimer

Educational use only. Nothing here is investment advice, a rating, or a representation of
the actual performance of any security. Source documents remain subject to their own terms.
License: **not yet selected** — see [LICENSE](LICENSE).
