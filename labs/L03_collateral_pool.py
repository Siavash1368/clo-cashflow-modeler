# %% [markdown]
# # L03 — Collateral pool
#
# **Status:** NOT STARTED (roadmap Phase 2). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# The pool aggregates loans. Contractual aggregates (e.g. Aggregate Principal
# Balance) exclude or haircut certain assets — they are not simple sums.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture definitions: 'Aggregate Principal Balance', 'Collateral Principal Amount'.
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# APB = sum(principal balance of non-excluded obligations)  (definition TBD)
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from datetime import date

from clo_modeler.collateral import CollateralPool, Loan, LoanTerms

# %% 5. Examine attributes and interfaces
# SYNTHETIC example values — not transaction data.
pool = CollateralPool()
for i in range(3):
    pool.add_loan(
        Loan(
            LoanTerms(
                loan_id=f"SYN-{i:03d}",
                obligor=f"Obligor {i}",
                original_par=1_000_000.0,
                maturity_date=date(2031, 1, 1),
                spread_bps=300.0,
            )
        )
    )
pool, [loan.loan_id for loan in pool]

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Implement CollateralPool.calculate_par_balance and aggregate_cashflows.
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Check pool totals equal the sum of loan-level results.

# %% [markdown]
# ## 9. Interview questions
# 1. Why might a defaulted loan be excluded from par in an OC test?
# 2. What data quality checks would you run on a loan tape?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
