# %% [markdown]
# # L01 — Transaction terms
#
# **Status:** NOT STARTED (roadmap Phase 1). Interactive laboratory: run cells with
# VS Code "Run Cell" (Python Interactive Window). Classes are imported from
# `clo_modeler`, never redefined here. Unfinished methods are NOT called
# automatically — calls are left commented out.

# %% [markdown]
# ## 1. Financial intuition
# A CLO is defined by its indenture: dates, note classes, tests and priorities.
# Everything the model does must trace back to a clause. Terms are immutable;
# what changes over time (balances, test results) is *state*, not terms.

# %% [markdown]
# ## 2. Contractual source provision
# Indenture (SRC-001): cover page, Article I definitions ('Closing Date',
# 'Payment Date', 'Reinvestment Period', 'Non-Call Period', 'Stated Maturity').
# Record section numbers in docs/TRANSACTION_SPECIFICATION.md.
#
# Indenture section reference: TBD

# %% [markdown]
# ## 3. Mathematical definition
# No formula: this lab establishes the inputs every later formula uses.
# Ordering constraint checked structurally: closing < first payment < maturity.
#
# Confirm every formula against the indenture definition before implementing.

# %% 4. Import the relevant class
from pathlib import Path

from clo_modeler.core import DealTerms, SourceReference, VerificationStatus
from clo_modeler.data import load_deal_config

# %% 5. Examine attributes and interfaces
cfg = load_deal_config(Path("configs/deals/mfic_bethesda_clo_2.yaml"))
print(cfg.deal_name)
print("TBD fields:", len(cfg.tbd_fields()))
cfg.tbd_fields()[:10]

# %% 6. Worked numerical example (placeholder)
# TODO: build a small hand-checkable example (synthetic numbers, clearly labelled).
# Expected result computed independently: TBD

# %% 7. Method implementation exercise (placeholder)
# Exercise: DealTerms.from_config(cfg)  ->  implement in src/clo_modeler/core/terms.py
# After implementing, call it here. Left commented to avoid running unfinished code:
# result = ...

# %% 8. Independent validation (placeholder)
# Re-read each populated field against the indenture; confirm every value
# has a section reference (ContractualValidator.check_source_coverage, Phase 8).

# %% [markdown]
# ## 9. Interview questions
# 1. What is the difference between the Reinvestment Period and the Non-Call Period?
# 2. Why separate immutable deal terms from mutable transaction state?
# 3. How would you handle a refinancing that changes a tranche spread?

# %% [markdown]
# ## 10. Learning notes
# - Date:
# - What I learned:
# - Open questions:
# - Copy durable notes to docs/LEARNING_LOG.md.
