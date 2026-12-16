# %% [markdown]
# # L09 — Reinvestment
#
# **Status:** NOT STARTED (roadmap Phase 6). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# During the reinvestment period the manager recycles principal into new loans
# subject to eligibility and quality tests, extending the deal's life.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture: 'Reinvestment Period', Reinvestment Criteria, post-reinvestment trading restrictions.
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# new_par = cash / purchase_price
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from clo_modeler.lifecycle import EventType, ReinvestmentManager, TransactionEvent

# %% 5. Examine attributes and interfaces
list(EventType)

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Implement ReinvestmentManager.is_reinvestment_period, evaluate_purchase, reinvest.
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Par purchased x price == cash used; tests pro forma pass.

# %% [markdown]
# ## 9. Interview questions
# 1. What can end the reinvestment period early?
# 2. How do reinvestment price assumptions affect equity returns?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
