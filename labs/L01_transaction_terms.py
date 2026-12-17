# %% [markdown]
# # L01 — Transaction terms and provenance
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L01_transaction_terms.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# DealTerms is the immutable contract: dates, classes, tests, fees and the Priority of
# Payments as data. Every populated value carries a SourceReference; missing values are None
# and `require()` refuses to use them.
#
# ## 2. Class under study
# `clo_modeler.core.terms.DealTerms`, `clo_modeler.core.provenance.SourceReference`,
# `clo_modeler.data.config.DealConfig` (Pydantic) -> `DealTerms.from_config`.
#
# ## 3. Attributes and methods
# closing_date, payment_dates(), determination_date(), tranches, oc_tests, ic_tests,
# fees, interest_rules, note_payment_sequence, sources, unresolved_provisions, require(),
# execution_issues(), amend().
#
# ## 4. Formulas
# Payment Date_k = BusinessDayAdjust(first + 3k months, day 23)
# Determination Date = Payment Date - 10 Business Days (MFIC §1.1 'Collection Period')

# %% 5. Numerical example — inputs
from datetime import date
from pathlib import Path
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").is_file())
from clo_modeler.core import DealTerms
from clo_modeler.data.config import load_deal_config
config = load_deal_config(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml")

# %% 6. Demonstration — run the implemented methods
terms = DealTerms.from_config(config)
dates = terms.payment_dates()
print(terms.issuer_name, terms.closing_date, "->", terms.stated_maturity)
print("first payment dates:", dates[:3], "determination:", terms.determination_date(dates[0]))
print("A-1 spread source:", terms.tranche("A-1").sources["spread_bps"].label())

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert dates[0] == date(2025, 7, 23)
assert terms.determination_date(dates[0]) == date(2025, 7, 9)
assert sum(t.original_balance for t in terms.tranches) == 529_600_000
assert terms.execution_issues() == []
print("L01: all checks passed")

# %% [markdown]
# ## 8. Explanation
# The configuration is converted field by field: Pydantic `Sourced` wrappers never reach the
# engine. `execution_issues()` would list any clause lacking a verified section.
#
# ## 9. Source code
# src/clo_modeler/core/terms.py, src/clo_modeler/data/config.py (build_domain_terms),
# configs/deals/mfic_bethesda_clo_2.yaml
#
# ## 10. Exercises
# 1. Amend the Reinvestment Period end with `terms.amend(...)` and confirm the original is unchanged.
# 2. Delete a section in a copy of the YAML and observe the executability check.
# 3. Why is 2027-01-25 (not 01-23) in the schedule?
