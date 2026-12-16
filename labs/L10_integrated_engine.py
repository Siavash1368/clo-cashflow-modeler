# %% [markdown]
# # L10 — Integrated engine
#
# **Status:** NOT STARTED (roadmap Phase 7). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# Next State, Period Cashflows = Engine(Current State, Deal Terms, Scenario Inputs)
# The engine composes collateral, tests, waterfalls and reinvestment each period.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture: Determination Date / Payment Date mechanics; Stated Maturity; redemption.
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# state_{t+1}, cf_t = step(state_t, terms, scenario)
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from clo_modeler.core import ScenarioAssumptions
from clo_modeler.engine import CLOEngine, SimulationRunner

# %% 5. Examine attributes and interfaces
ScenarioAssumptions(name="lab-example")

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: Implement CLOEngine.step and CLOEngine.run once Phases 2-6 are complete.
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# FinancialValidator checks each period; regression vs stored baseline.

# %% [markdown]
# ## 9. Interview questions
# 1. Why make the engine stateless between calls?
# 2. How do you find the first period where your model diverges from a trustee report?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
