# %% [markdown]
# # L04 — Tranches, interest, deferral and the Note Payment Sequence
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L04_tranche.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# Each class accrues interest on its balance; deferrable classes capitalise unpaid interest;
# principal is paid in the Note Payment Sequence.
#
# ## 2. Class under study
# `Tranche` (TrancheTerms + TrancheState), `CapitalStructure`, `apply_note_payment_sequence`.
#
# ## 3. Attributes and methods
# interest_rate(), accrue_interest(), record_interest_due(), pay_interest(), defer_interest(),
# pay_deferred_interest(), pay_principal(), bond_factor(); controlling_class().
#
# ## 4. Formulas
# I_j = (B_j + S_j) x (max(r, 0) + s_j) x days/360  (MFIC §2.7(a),(g))

# %% 5. Numerical example — inputs
from datetime import date
from clo_modeler.core import DayCountConvention as DC
from clo_modeler.liabilities import CapitalStructure, Tranche, TrancheTerms, apply_note_payment_sequence
a = Tranche(TrancheTerms("A", 1, 80e6, spread_bps=100, day_count=DC.ACT_360, is_deferrable=False, reference_rate_floor=0.0))
b = Tranche(TrancheTerms("B", 2, 10e6, spread_bps=200, day_count=DC.ACT_360, is_deferrable=True, reference_rate_floor=0.0))
cs = CapitalStructure([a, b])

# %% 6. Demonstration — run the implemented methods
due_b = b.accrue_interest(date(2025, 1, 1), date(2025, 4, 1), 0.03)
b.record_interest_due(due_b)
b.pay_interest(100_000)
deferred = b.defer_interest()
unused, payments = apply_note_payment_sequence(cs, [("principal", "A"), ("interest", "B"), ("deferred", "B"), ("principal", "B")], 81e6)
print(f"B due {due_b:,.0f}, deferred {deferred:,.0f}", payments, "controlling:", cs.controlling_class())

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert abs(due_b - 125_000) < 1e-6 and abs(deferred - 25_000) < 1e-6
assert payments[0] == ("principal", "A", 80e6) and payments[1] == ("deferred", "B", 25_000)
assert cs.controlling_class() == "B"
print("L04: all checks passed")

# %% [markdown]
# ## 8. Explanation
# Deferred Interest is capitalised into the balance, so it is in the OC denominator and bears
# interest; the Note Payment Sequence repays it before Class B principal.
#
# ## 9. Source code
# src/clo_modeler/liabilities/tranche.py, capital_structure.py, payment_sequence.py
#
# ## 10. Exercises
# 1. Try `defer_interest()` on class A — why does it raise?
# 2. Compute B's next-period interest on 10,025,000.
# 3. What changes once A is fully repaid (controlling class)?
