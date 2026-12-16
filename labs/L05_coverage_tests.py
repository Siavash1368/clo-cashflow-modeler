# %% [markdown]
# # L05 — Coverage tests (OC / IC)
#
# **Status:** NOT STARTED (roadmap Phase 4). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# OC and IC tests protect senior noteholders: when a test fails, cash is
# diverted from junior payments to pay down senior notes until cured.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture: Overcollateralization Ratio Test, Interest Coverage Test, thresholds table.
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# OC_k = Adjusted Collateral Par / sum(balance of classes senior to or pari with k)
# IC_k = (Interest Proceeds - senior expenses) / sum(interest due senior through k)
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from clo_modeler.coverage import CollateralAdjustments, ICTest, OCTest

# %% 5. Examine attributes and interfaces
oc = OCTest(name="TBD", tranche_id="TBD")  # threshold None = TBD
oc

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Implement CollateralAdjustments.calculate_adjusted_par, OCTest.calculate_ratio/evaluate.
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Compare against a trustee report's OC/IC section once obtained.

# %% [markdown]
# ## 9. Interview questions
# 1. How does a CCC excess haircut affect the OC numerator?
# 2. Why does IC testing often start only after the first few payment dates?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
