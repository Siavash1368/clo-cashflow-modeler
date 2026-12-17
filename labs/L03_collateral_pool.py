# %% [markdown]
# # L03 — Collateral pool and portfolio metrics
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L03_collateral_pool.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# The pool aggregates loan cash flows into proceeds and supports par-weighted metrics.
#
# ## 2. Class under study
# `CollateralPool`, `CollateralCashflowEngine`, `PortfolioMetrics`.
#
# ## 3. Attributes and methods
# calculate_par_balance(), defaulted_balance(), aggregate_cashflows(), classify_proceeds(),
# calculate_was/warf/wal/warr(), rating/industry distributions.
#
# ## 4. Formulas
# WAS = sum(B_i s_i)/sum(B_i);  WARF = sum(B_i RF_i)/sum(B_i);  WAL = sum(t_k P_k)/sum(P_k)

# %% 5. Numerical example — inputs
from datetime import date
from clo_modeler.collateral import CollateralPool, CollateralCashflowEngine, Loan, LoanState, LoanTerms
from clo_modeler.compliance import PortfolioMetrics
from clo_modeler.core import DayCountConvention as DC
def mk(i, par, s, r, m):
    return Loan(LoanTerms(i, i, par, m, spread_bps=s, day_count=DC.ACT_360, rating_sp=r,
                          agency_recovery_rate=0.45), LoanState(par))
pool = CollateralPool([mk("A", 100e6, 300, "B+", date(2027, 1, 1)), mk("B", 200e6, 400, "B", date(2029, 1, 1)),
                       mk("C", 300e6, 500, "B-", date(2031, 1, 1))])

# %% 6. Demonstration — run the implemented methods
m = PortfolioMetrics(pool)
was, warf, wal = m.calculate_was(), m.calculate_warf(), m.calculate_wal(date(2025, 1, 1))
print(f"WAS {was:.4%}  WARF {warf:,.1f}  WAL {wal:.4f}")
interest, principal = CollateralCashflowEngine().classify_proceeds({"interest": 1.0, "scheduled_principal": 2.0,
                                                                    "prepayment": 3.0, "recovery": 4.0})
print(interest, principal)

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert abs(was - 2600 / 600 / 100) < 1e-12
assert abs(warf - 1_813_000 / 600) < 1e-9
assert abs(wal - 1_022_500 / 219_000) < 1e-9
assert principal["recoveries"] == 4.0  # recoveries are Principal Proceeds (MFIC §1.1)
print("L03: all checks passed")

# %% [markdown]
# ## 8. Explanation
# WARF here uses an illustrative factor scale; the MFIC indenture uses Fitch/S&P matrix tests
# that are not reproduced (recorded as unresolved provisions).
#
# ## 9. Source code
# src/clo_modeler/collateral/pool.py, src/clo_modeler/collateral/engine.py, src/clo_modeler/compliance/metrics.py
#
# ## 10. Exercises
# 1. Default loan C and recompute WAS (defaulted par is excluded).
# 2. Add an amortization schedule and recompute WAL.
# 3. Load data/synthetic/mfic_synthetic_portfolio.csv and print `summary()`.
