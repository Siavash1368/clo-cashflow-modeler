# %% [markdown]
# # L02 — Collateral loan
#
# **Status:** NOT STARTED (roadmap Phase 2). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# Each broadly syndicated / middle-market loan pays a floating coupon
# (reference rate, often floored, plus spread), amortizes, may prepay or default.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture definitions: 'Collateral Obligation', 'Defaulted Obligation',
# 'Principal Balance'. Loan-level terms come from the collateral schedule (not obtained).
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# coupon = max(ref_rate, floor) + spread_bps / 10_000
# interest = par x coupon x year_fraction(start, end, day_count)
# SMM = 1 - (1 - CPR)^(1/12)  (convention to be confirmed in ASSUMPTIONS.md)
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from datetime import date

from clo_modeler.collateral import Loan, LoanState, LoanTerms
from clo_modeler.core import RateType

# %% 5. Examine attributes and interfaces
# SYNTHETIC example values — not transaction data.
terms = LoanTerms(
    loan_id="SYN-001",
    obligor="Synthetic Obligor",
    original_par=1_000_000.0,
    maturity_date=date(2031, 6, 30),
    rate_type=RateType.FLOATING,
    spread_bps=350.0,
)
loan = Loan(terms)
loan, loan.state

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Implement Loan.coupon_rate, Loan.accrue_interest, Loan.apply_prepayment,
# Loan.apply_default and Loan.receive_recovery (src/clo_modeler/collateral/loan.py).
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Recompute one period's interest by hand / in a spreadsheet and compare.

# %% [markdown]
# ## 9. Interview questions
# 1. How does a SOFR floor change loan cash flows when rates fall?
# 2. What happens to accrued interest when a loan defaults?
# 3. How do you convert CPR to a monthly SMM and why?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
