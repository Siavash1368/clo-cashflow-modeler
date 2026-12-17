# %% [markdown]
# # L09 — Reinvestment and lifecycle
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L09_reinvestment.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# During the Reinvestment Period principal buys new collateral subject to eligibility and
# concentration tests; the period ends on a fixed date or earlier (acceleration, manager election).
#
# ## 2. Class under study
# `ReinvestmentManager`, `TransactionEvent`.
#
# ## 3. Attributes and methods
# is_reinvestment_period(), build_candidate(), evaluate_purchase(), reinvest().
#
# ## 4. Formulas
# par purchased = cash / price  (price < 1 creates par)

# %% 5. Numerical example — inputs
import sys
from pathlib import Path
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").is_file())
sys.path.insert(0, str(ROOT))  # makes the shared tiny test deal (tests/conftest.py) importable
from datetime import date
from tests.conftest import make_loan, make_scenario, make_state, make_tiny_terms
from clo_modeler.collateral import CollateralPool
from clo_modeler.lifecycle import ReinvestmentManager
terms = make_tiny_terms()
state = make_state(terms, CollateralPool([make_loan("L1", 90e6)]))
mgr = ReinvestmentManager(terms, lot_fraction=0.01)

# %% 6. Demonstration — run the implemented methods
print("in RP on 2025-04-01:", mgr.is_reinvestment_period(date(2025, 4, 1), state))
print("in RP on 2025-10-01:", mgr.is_reinvestment_period(date(2025, 10, 1), state))
spent = mgr.reinvest(5e6, state, make_scenario(reinvestment_price=0.98), date(2025, 4, 1))
print(f"spent {spent:,.0f}, pool par {state.pool.calculate_par_balance():,.0f}, loans {len(state.pool)}")

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert mgr.is_reinvestment_period(date(2025, 7, 1), state)       # inclusive end date
assert not mgr.is_reinvestment_period(date(2025, 7, 2), state)
assert abs(state.pool.calculate_par_balance() - (90e6 + 5e6 / 0.98)) < 1e-3
print("L09: all checks passed")

# %% [markdown]
# ## 8. Explanation
# Lots are capped at 1% of target par so each synthetic obligor stays inside obligor limits.
#
# ## 9. Source code
# src/clo_modeler/lifecycle/reinvestment.py, events.py
#
# ## 10. Exercises
# 1. Run configs/scenarios/early_rp_end.yaml and find the first A-1 paydown.
# 2. What does acceleration do to the Reinvestment Period (§1.1 clause (ii))?
