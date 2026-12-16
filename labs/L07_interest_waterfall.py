# %% [markdown]
# # L07 — Interest waterfall
#
# **Status:** NOT STARTED (roadmap Phase 5). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# Interest Proceeds pay taxes, fees and expenses, then note interest in
# seniority order, with coverage-test cures interleaved, then the residual.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture: Priority of Payments — application of Interest Proceeds (transcribe clause by clause).
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# cash_after_step_k = cash_before_k - min(cash_before_k, due_k)
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from clo_modeler.waterfall import InterestWaterfall, PaymentCategory, PaymentRule

# %% 5. Examine attributes and interfaces
rule = PaymentRule(step_id="TBD", description="placeholder", category=PaymentCategory.OTHER)
InterestWaterfall([rule]).rules

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Transcribe the interest priority into PaymentRule objects;
# then implement InterestWaterfall.execute.
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Cash conservation per period; step-by-step tie-out to trustee report.

# %% [markdown]
# ## 9. Interview questions
# 1. Where does an OC cure payment sit relative to junior interest?
# 2. What is a senior expense cap and why does it exist?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
