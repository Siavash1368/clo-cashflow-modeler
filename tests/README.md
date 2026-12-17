# Tests

| Folder | Purpose | Marker |
|---|---|---|
| `benchmarks/` | 13 independent hand-calculated benchmarks (expected values derived in docstrings) | `financial` |
| `unit/` | Components, configuration, extraction, analytics, repository assets | `financial`, `infrastructure` |
| `integration/` | Full MFIC and illustrative runs from configuration files | `integration` |
| `regression/` | Trustee-report regression — skipped: no public trustee report | `regression` |

`conftest.py` defines a tiny synthetic deal (A 80m, B 10m deferrable, SUB 15m) whose results can be
computed by hand. Infrastructure tests prove the repository works; financial tests compare with
independent expectations. Neither is proof of agreement with a third-party model.
