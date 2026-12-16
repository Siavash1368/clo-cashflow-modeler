# %% [markdown]
# # L08 — Principal waterfall
#
# **Status:** NOT STARTED (roadmap Phase 5). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# Principal Proceeds are reinvested during the reinvestment period;
# afterwards they pay notes sequentially. They also cover interest shortfalls.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture: Priority of Payments — application of Principal Proceeds.
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# Sequential paydown: pay class 1 to zero, then class 2, ...
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from clo_modeler.waterfall import PrincipalWaterfall, WaterfallResult

# %% 5. Examine attributes and interfaces
WaterfallResult()

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Transcribe the principal priority; implement PrincipalWaterfall.execute.
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Principal paid + reinvested + retained == principal proceeds.

# %% [markdown]
# ## 9. Interview questions
# 1. How do principal proceeds cure an interest shortfall on senior notes?
# 2. What is a Special Redemption?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
