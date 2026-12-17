# %% [markdown]
# # L02 — Corporate loan cash flows
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L02_loan.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# A floating-rate loan pays max(SOFR, floor) + spread on performing par, amortizes,
# prepays and may default; recoveries arrive after a lag.
#
# ## 2. Class under study
# `clo_modeler.collateral.loan.Loan` = LoanTerms (immutable) + LoanState (mutable).
#
# ## 3. Attributes and methods
# coupon_rate(), accrue_interest(), calculate_scheduled_principal(), apply_prepayment(),
# apply_default(), process_recoveries(), project_period().
#
# ## 4. Formulas
# coupon = max(r, floor) + s;  I = B x coupon x days/360
# SMM = 1 - (1 - CPR)^t,  MDR = 1 - (1 - CDR)^t,  t = days/365
# Order: default -> recovery -> interest -> scheduled principal -> prepayment

# %% 5. Numerical example — inputs
from datetime import date
from clo_modeler.collateral import Loan, LoanState, LoanTerms
from clo_modeler.core import DayCountConvention, ScenarioAssumptions
loan = Loan(LoanTerms("SYN-1", "Synthetic", 1_000_000, date(2030, 1, 1), spread_bps=350,
                      reference_rate_floor=0.01, day_count=DayCountConvention.ACT_360), LoanState(1_000_000))
sc = ScenarioAssumptions("lab", cpr=0.20, cdr=0.10, recovery_rate=0.6, recovery_lag_months=0,
                         reference_rate_curve=(0.03,))

# %% 6. Demonstration — run the implemented methods
interest = loan.accrue_interest(date(2025, 1, 1), date(2025, 4, 1), 0.03)
flows = loan.copy().project_period(date(2025, 1, 1), date(2025, 4, 1), sc, 1)
print(f"interest {interest:,.2f}", {k: round(v, 2) for k, v in flows.items()})

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
t = 90 / 365
mdr, smm = 1 - 0.9**t, 1 - 0.8**t
assert abs(interest - 16_250.00) < 1e-6
assert abs(flows["default"] - 1_000_000 * mdr) < 1e-6
assert abs(flows["recovery"] - 0.6 * 1_000_000 * mdr) < 1e-6  # zero lag
assert abs(flows["prepayment"] - 1_000_000 * (1 - mdr) * smm) < 1e-6
print("L02: all checks passed")

# %% [markdown]
# ## 8. Explanation
# Defaults come first and stop accruing, so prepayment and interest apply only to surviving
# par: no dollar is double counted.
#
# ## 9. Source code
# src/clo_modeler/collateral/loan.py
#
# ## 10. Exercises
# 1. Set SOFR to 0.5% — which term binds?
# 2. Use a 6-month recovery lag and find the period the cash arrives.
# 3. Switch `default_mode='stochastic'` and explain the result.
