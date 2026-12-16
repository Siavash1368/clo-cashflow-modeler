# %% [markdown]
# # L06 — Portfolio compliance
#
# **Status:** NOT STARTED (roadmap Phase 4). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# Collateral quality tests (WAS, WARF, WAL, diversity) and concentration limits
# constrain what the manager can buy; they matter most during reinvestment.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture: Collateral Quality Test, Concentration Limitations, Eligibility Criteria.
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# WAS = sum(par_i x spread_i) / sum(par_i)  (subject to the indenture's exact definition)
# WARF = sum(par_i x RF_i) / sum(par_i)
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from clo_modeler.compliance import (
    CollateralQualityTests,
    ConcentrationTests,
    EligibilityTests,
    PortfolioMetrics,
)

# %% 5. Examine attributes and interfaces
ConcentrationTests().limits  # empty until populated from the indenture

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Implement PortfolioMetrics.calculate_was / calculate_warf.
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Reconcile WAS/WARF to a trustee report.

# %% [markdown]
# ## 9. Interview questions
# 1. What is a 'maintain or improve' test?
# 2. Why do diversity scores use industry groupings?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
