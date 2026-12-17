# %% [markdown]
# # L07 — Interest Priority of Payments
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L07_interest_waterfall.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# Interest Proceeds pay fees, senior interest, coverage cures, junior interest and residual
# strictly in order; each clause writes an audit-trace row.
#
# ## 2. Class under study
# `PaymentRule`, `InterestWaterfall`, `WaterfallContext`, `WaterfallResult`.
#
# ## 3. Attributes and methods
# execute(available, state, terms, period, context) -> payments, unpaid, trace, cure_paid.
#
# ## 4. Formulas
# cash_after = cash_before - min(cash_before, amount_due)   (per clause, in order)

# %% 5. Numerical example — inputs
import sys
from pathlib import Path
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").is_file())
sys.path.insert(0, str(ROOT))  # makes the shared tiny test deal (tests/conftest.py) importable
from datetime import date
from tests.conftest import make_state, make_tiny_terms
from clo_modeler.collateral import CollateralPool
from clo_modeler.coverage import CoverageCalculator, CoverageInputs
from clo_modeler.waterfall import InterestWaterfall, WaterfallContext
terms = make_tiny_terms()          # A 80m (+100 bp), B 10m (+200 bp, deferrable), SUB 15m
state = make_state(terms, CollateralPool())
for t in state.capital_structure.secured:
    t.record_interest_due(t.accrue_interest(date(2025, 1, 1), date(2025, 4, 1), 0.03))
ctx = WaterfallContext(period=1, note_payment_sequence=terms.note_payment_sequence,
                       coverage=CoverageCalculator(terms.oc_tests, (), terms.note_payment_sequence),
                       coverage_inputs=CoverageInputs(92e6, 10e6, 0, {}), failing_groups={"A", "AB"},
                       fee_due={"taxes": 0, "admin_capped": 0, "senior_management_fee": 0, "admin_excess": 0})

# %% 6. Demonstration — run the implemented methods
res = InterestWaterfall().execute(10_000_000, state, terms, 1, ctx)
for row in res.trace:
    if row["paid"] or row["condition_met"]:
        print(f'{row["step_id"]:<4} {row["description"]:<12} due {row["amount_due"]:>14,.2f} paid {row["paid"]:>14,.2f}')

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert abs(res.cure_paid["A"] - 3_333_333.33) < 0.02
assert abs(res.residual_paid - 2_711_363.64) < 0.05
print("L07: all checks passed")

# %% [markdown]
# ## 8. Explanation
# With adjusted par 92m both groups fail: 3.33m cures the A test, a further 3.03m the A/B test
# (92/1.1 = 83.64m maximum A+B balance); the subordinated notes receive the rest.
#
# ## 9. Source code
# src/clo_modeler/waterfall/rules.py, priority.py; configs/deals/mfic_bethesda_clo_2.yaml (waterfalls.interest)
#
# ## 10. Exercises
# 1. Set failing_groups to empty — what does SUB receive?
# 2. Reduce cash to 850,000 and inspect B's shortfall.
# 3. Map each MFIC clause (A)-(R) to its category.
