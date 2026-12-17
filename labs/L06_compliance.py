# %% [markdown]
# # L06 — Concentration limitations and eligibility
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L06_compliance.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# Reinvestment must keep the portfolio within the Concentration Limitations (or maintain /
# improve a failing test) and buy only eligible assets.
#
# ## 2. Class under study
# `ConcentrationTests`, `EligibilityTests`, `CollateralQualityTests`.
#
# ## 3. Attributes and methods
# evaluate(), evaluate_with_purchase() (maintain-or-improve), is_eligible().
#
# ## 4. Formulas
# share_k = par in bucket k / Collateral Principal Amount  <= limit_k

# %% 5. Numerical example — inputs
from datetime import date
from pathlib import Path
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").is_file())
from clo_modeler.core import DealTerms, VerificationStatus
from clo_modeler.data import CollateralDataLoader
from clo_modeler.data.config import load_deal_config
from clo_modeler.compliance import ConcentrationTests
terms = DealTerms.from_config(load_deal_config(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml"))
pool = CollateralDataLoader(ROOT / "data/synthetic/mfic_synthetic_portfolio.csv", VerificationStatus.SYNTHETIC).load()

# %% 6. Demonstration — run the implemented methods
tests = ConcentrationTests(terms.concentration_limits)
results = {c.name: c for c in tests.evaluate(pool)}
for c in results.values():
    print(f"{c.name:<30} {c.value:8.2%} vs {c.threshold:7.2%}  {'pass' if c.passed else 'FAIL'}")

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert all(c.passed for c in results.values())
assert results["max_single_obligor"].threshold == 0.025  # MFIC §1.1 (iii)
print("L06: all checks passed")

# %% [markdown]
# ## 8. Explanation
# The synthetic pool was generated to comply with the verified MFIC limits; the same tests
# run pro forma on each reinvestment lot.
#
# ## 9. Source code
# src/clo_modeler/compliance/concentration.py, eligibility.py, quality.py
#
# ## 10. Exercises
# 1. Build a 20m single-obligor candidate and run `evaluate_with_purchase`.
# 2. Which limit binds first if all reinvestment goes to one industry?
# 3. Add an EligibilityCriteria with max_maturity and test a 2040 loan.
