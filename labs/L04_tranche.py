# %% [markdown]
# # L04 — Tranche
#
# **Status:** NOT STARTED (roadmap Phase 3). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# Notes are paid sequentially by seniority. Junior classes may defer interest
# (PIK) without an Event of Default; senior classes generally may not.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture: Note Interest Rate, interest accrual, deferral provisions, capital structure table.
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# interest_due = balance x (ref_rate + spread_bps/10_000) x year_fraction
# balance_t+1 = balance_t - principal_paid + capitalised_interest
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from clo_modeler.liabilities import CapitalStructure, Tranche, TrancheState, TrancheTerms

# %% 5. Examine attributes and interfaces
# SYNTHETIC placeholder classes — the real classes come from the indenture.
senior = Tranche(TrancheTerms("SYN-SENIOR", priority_rank=1), TrancheState(current_balance=100.0))
junior = Tranche(TrancheTerms("SYN-JUNIOR", priority_rank=2), TrancheState(current_balance=20.0))
cs = CapitalStructure([junior, senior])
cs, cs.senior_to_or_pari("SYN-JUNIOR")

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Implement Tranche.accrue_interest, pay_interest and pay_principal.
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Roll-forward of balances must tie (FinancialValidator.check_tranche_balances).

# %% [markdown]
# ## 9. Interview questions
# 1. What is deferred interest and which classes can defer?
# 2. Why is interest typically ACT/360 for floating-rate notes?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
