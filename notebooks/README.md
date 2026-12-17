# Analytical notebooks

| Notebook | Topic |
|---|---|
| B01 | Indenture reverse engineering: sources, terms, structure, tests, waterfalls as data, unresolved provisions |
| B02 | Document extraction: parsing, regex, normalisation, config comparison, optional AI, review gate |
| B03 | Collateral and compliance: loan math, defaults/recoveries, metrics, Concentration Limitations |
| B04 | CLO cash flow engine: step, coverage tests, waterfall traces, projections, reinvestment, diversion |
| B05 | Validation and reconciliation: benchmarks, invariants, contractual checks, sensitivities, external data |
| B06 | Projections and reporting: scenarios, tranche analytics, charts, Monte Carlo, exports |

Generated from `scripts/build_notebooks.py` and committed **executed** (outputs are evidence).
Regenerate: `python scripts/build_notebooks.py` (≈4 minutes). Notebooks call the package only; no
financial logic is duplicated. Paths are resolved from the repository root at run time.
