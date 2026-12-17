# %% [markdown]
# # L05 — OC/IC tests and cure amounts
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L05_coverage_tests.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# Coverage tests compare adjusted collateral par and interest to note balances and interest;
# failures divert cash to senior principal until the tests pass pro forma.
#
# ## 2. Class under study
# `CollateralAdjustments`, `OCTest`, `ICTest`, `CoverageCalculator`.
#
# ## 3. Attributes and methods
# calculate_adjusted_par(), ccc_excess_allocation(), OCTest.evaluate()/cure_amount(),
# CoverageCalculator.evaluate()/cure_amount().
#
# ## 4. Formulas
# OC = ACPA / (balances senior through class);  IC = (A - B) / C
# Cure (interest-funded) P = max(0, D - A/OC_req)
# Cure (principal-cash-funded) P = (OC_req D - A)/(OC_req - 1)

# %% 5. Numerical example — inputs
from datetime import date
from clo_modeler.collateral import CollateralPool, Loan, LoanState, LoanTerms
from clo_modeler.core.terms import CollateralTerms
from clo_modeler.coverage import CollateralAdjustments, OCTest
from clo_modeler.core import DayCountConvention as DC
def mk(i, par, r, mv):
    return Loan(LoanTerms(i, i, par, date(2030, 1, 1), spread_bps=400, day_count=DC.ACT_360, rating_sp=r), LoanState(par, market_price=mv))
pool = CollateralPool([mk("B1", 80e6, "B", 1.0), mk("C1", 12e6, "CCC", 0.6), mk("C2", 8e6, "CCC+", 0.8)])
terms = CollateralTerms(ccc_excess_threshold=0.075)

# %% 6. Demonstration — run the implemented methods
adj = CollateralAdjustments(pool, terms)
acpa = adj.calculate_adjusted_par()
oc = OCTest("Class A OC", "A", 1.20)
print(adj.ccc_excess_allocation(), f"ACPA {acpa:,.0f}", oc.evaluate(acpa, 80e6).detail)
print(f"cure (interest) {oc.cure_amount(92e6, 80e6):,.2f}  cure (principal) {oc.cure_amount(92e6, 80e6, numerator_reduces=True):,.2f}")

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert abs(acpa - 95_100_000) < 1e-6  # 100m - (12m x 0.4 + 0.5m x 0.2)
assert abs(oc.cure_amount(92e6, 80e6) - 3_333_333.333) < 1e-2
assert abs(oc.cure_amount(92e6, 80e6, numerator_reduces=True) - 20e6) < 1e-2
print("L05: all checks passed")

# %% [markdown]
# ## 8. Explanation
# The CCC Excess uses the lowest-Market-Value CCC loans first (MFIC §1.1 'CCC Excess').
# Paying notes from principal cash also lowers the numerator, so the cure is much larger.
#
# ## 9. Source code
# src/clo_modeler/coverage/adjustments.py, oc.py, ic.py, calculator.py
#
# ## 10. Exercises
# 1. Raise C1's market price to 0.9 — what happens to the adjustment?
# 2. Add a defaulted loan and check the lesser-of carrying value.
# 3. Why does the IC test start in period 2 for MFIC?
