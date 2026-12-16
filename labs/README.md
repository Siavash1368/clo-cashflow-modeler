# Interactive laboratories

Python files using VS Code `# %%` cells. Open one, then *Run Cell* (Shift+Enter) to send
cells to the Python Interactive Window. The working directory is the repository root
(`jupyter.notebookFileRoot`).

Each lab has ten sections: financial intuition, contractual source, mathematical
definition, import, interface exploration, worked example, implementation exercise,
independent validation, interview questions and learning notes.

Labs import classes from `clo_modeler`; they never redefine them. Calls to unfinished
methods are commented out so running a whole lab never triggers placeholder code.

| Lab | Component | Phase |
|---|---|---|
| L01 | Transaction terms | 1 |
| L02 | Loan | 2 |
| L03 | Collateral pool | 2 |
| L04 | Tranche | 3 |
| L05 | Coverage tests | 4 |
| L06 | Compliance | 4 |
| L07 | Interest waterfall | 5 |
| L08 | Principal waterfall | 5 |
| L09 | Reinvestment | 6 |
| L10 | Integrated engine | 7 |
