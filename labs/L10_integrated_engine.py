# %% [markdown]
# # L10 — Integrated engine and validation
#
# Interactive study lab (VS Code / PyCharm "Run Cell", or `python labs/L10_integrated_engine.py`).
# Classes are imported from `clo_modeler`; nothing is redefined here. Every number
# below is SYNTHETIC teaching data unless a section reference to the indenture is given.
#
# ## 1. Concept
# `engine.step(state, terms, scenario)` advances one Payment Date; `run` repeats to maturity,
# redemption or termination; every period is validated.
#
# ## 2. Class under study
# `CLOEngine`, `SimulationRunner`, `FinancialValidator`, `TrancheAnalytics`.
#
# ## 3. Attributes and methods
# step(), run(), SimulationResult.to_frame()/tranche_cashflows()/coverage_frame()/trace_frame().
#
# ## 4. Formulas
# (S_{t+1}, CF_t) = F(S_t, Theta, X_t);  sources = uses + retained cash each period

# %% 5. Numerical example — inputs
from pathlib import Path
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").is_file())
from clo_modeler.engine import SimulationRunner
from clo_modeler.analytics import TrancheAnalytics
runner = SimulationRunner(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml", ROOT / "configs/scenarios/base.yaml")

# %% 6. Demonstration — run the implemented methods
result = runner.run()
frame = result.to_frame()
print(frame[["period", "payment_date", "lifecycle", "note_principal_paid", "subordinated_distributions"]].head(3))
a1 = TrancheAnalytics(result, "A-1").summary()
print({k: a1[k] for k in ("wal_years", "irr", "discount_margin", "principal_loss")})

# %% 7. Expected output — independent check (fails loudly if the engine disagrees)
assert result.validation_passed()
assert abs(a1["discount_margin"] - 0.0148) < 1e-8   # DM at par = contractual spread when no loss
print("L10: all checks passed")

# %% [markdown]
# ## 8. Explanation
# Discount margin at par equals the 148 bp spread because the note is repaid in full and is
# discounted on its own ACT/360 accrual basis — a useful end-to-end consistency check.
#
# ## 9. Source code
# src/clo_modeler/engine/clo_engine.py, runner.py; src/clo_modeler/validation/financial.py
#
# ## 10. Exercises
# 1. Run the severe_combined scenario and list the cash-diversion events.
# 2. Step manually three times and compare with `run()`.
# 3. Explain why the base A-1..C balance equals $399.0m at 2025-12-31.
