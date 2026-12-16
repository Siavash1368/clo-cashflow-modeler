# Role mapping — Senior Data Management Professional, Cashflow Modeler (Securitized Products)

Independent educational project; not affiliated with Bloomberg. "Completed" means
implemented **and** validated. As of initialization, nothing financial is completed.

| Responsibility | Planned functionality | Completed implementation | Evidence location |
|---|---|---|---|
| CLO transaction reverse engineering | Read the MFIC Bethesda CLO 2 indenture; transcribe terms, tests and priorities with section references | Template only | docs/TRANSACTION_SPECIFICATION.md, notebooks/B01 |
| Python-based cash flow modeling | OO model: loans, pool, tranches, coverage tests, waterfalls, reinvestment, engine | Interfaces only | src/clo_modeler/, docs/METHOD_REGISTRY.md |
| Model maintenance | Terms/state/scenario separation; config-driven deals; changelog; registry | Structure in place | docs/ARCHITECTURE.md, CHANGELOG.md |
| Automated document extraction | EDGAR retrieval, HTML parsing, regex defined-term extraction, optional AI assist (never sole source) | Fetch script; parser interfaces | scripts/fetch_sec_documents.py, clo_modeler.extraction |
| Financial data management | Source register, provenance labels, versioned snapshots, loan tape loader | Source register; provenance types; config schemas | docs/SOURCE_REGISTER.md, clo_modeler.data |
| Monthly projections | Re-run projections on each new trustee report via snapshots + scenarios | Not started | clo_modeler.engine, clo_modeler.analytics |
| Validation and debugging | Accounting invariants, contractual validator, trustee reconciliation, first-difference analysis, waterfall trace | Placeholder-guard tests only | docs/VALIDATION_FRAMEWORK.md, clo_modeler.validation |
| Data quality | Loader validation rules, schema validation, unit conventions | Config schema validation | clo_modeler.data.config, docs/DATA_DICTIONARY.md |
| Technical communication | Architecture/class/method docs, labs, learning log, notebooks | Documentation set | docs/, labs/, notebooks/ |

Explicitly out of scope: credit rating assignment.
