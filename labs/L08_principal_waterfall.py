# %% [markdown]
# # L08 — Principal Priority of Payments and enforcement
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L08_principal_waterfall.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# Principal Proceeds first cover interest-waterfall shortfalls and cures; during the RP they
# are reinvested, afterwards they amortize the notes. After acceleration a combined priority applies.
#
# ## 2. Class under study
# `PrincipalWaterfall`, `EnforcementWaterfall`.
#
# ## 3. Attributes and methods
# execute(...); conditions in_reinvestment_period / after_reinvestment_period / controlling_class:X.
#
# ## 4. Formulas
# Sequential paydown: A until 0, then B interest, B deferred, B principal.

# %% 5. Numerical example — inputs
import sys
from pathlib import Path
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").is_file())
sys.path.insert(0, str(ROOT))  # makes the shared tiny test deal (tests/conftest.py) importable
from datetime import date
from tests.conftest import make_state, make_tiny_terms
from clo_modeler.collateral import CollateralPool
from clo_modeler.waterfall import EnforcementWaterfall, PrincipalWaterfall, WaterfallContext
terms = make_tiny_terms()
def ctx(**kw):
    return WaterfallContext(period=3, note_payment_sequence=terms.note_payment_sequence, **kw)

# %% 6. Demonstration — run the implemented methods
state = make_state(terms, CollateralPool())
state.capital_structure.get("A").pay_principal(65e6)  # A down to 15m
after_rp = PrincipalWaterfall().execute(20e6, state, terms, 3, None, ctx(in_reinvestment_period=False))
state2 = make_state(terms, CollateralPool())
in_rp = PrincipalWaterfall().execute(20e6, state2, terms, 1, None, ctx(in_reinvestment_period=True))
state3 = make_state(terms, CollateralPool())
enf = EnforcementWaterfall().execute(50e6, state3, terms, 1, ctx())
print(after_rp.principal_paid, in_rp.reinvestment_cash, enf.principal_paid)

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert after_rp.principal_paid == {"A": 15e6, "B": 5e6}
assert in_rp.reinvestment_cash == 20e6
assert enf.principal_paid == {"A": 50e6}
print("L08: all checks passed")

# %% [markdown]
# ## 8. Explanation
# The same rule interpreter runs all three priorities; only the rule lists and conditions differ.
#
# ## 9. Source code
# src/clo_modeler/waterfall/priority.py
#
# ## 10. Exercises
# 1. Make the Payment Date a Redemption Date (is_redemption_date=True).
# 2. Why does MFIC pay Class C interest from principal only when C is the Controlling Class?
