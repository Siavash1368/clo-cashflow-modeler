# Study labs (L01–L10)

Python files with `# %%` cells (VS Code / PyCharm "Run Cell"), also runnable as scripts:
`python labs/L05_coverage_tests.py`. Each lab has ten sections — concept, class under study,
attributes and methods, formulas, numerical example, demonstration, expected output
(self-checking assertions), explanation, source code, exercises — and prints
`all checks passed` when the engine agrees with the independent expectation.

| Lab | Topic |
|---|---|
| L01 | Transaction terms and provenance |
| L02 | Corporate loan cash flows |
| L03 | Collateral pool and portfolio metrics |
| L04 | Tranches, deferral, Note Payment Sequence |
| L05 | OC/IC tests and cure amounts |
| L06 | Concentration limitations and eligibility |
| L07 | Interest Priority of Payments |
| L08 | Principal Priority of Payments and enforcement |
| L09 | Reinvestment and lifecycle |
| L10 | Integrated engine and validation |

Labs import classes from `clo_modeler`; they never redefine them. L07–L09 reuse the tiny
hand-computable deal from `tests/conftest.py`. Study companion: `docs/CLO_MODEL_DEVELOPMENT_HANDBOOK.md`.
