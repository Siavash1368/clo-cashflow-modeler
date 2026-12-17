"""Reconciliation of model output against reference data.

No authentic MFIC Bethesda CLO 2 trustee report is public, so period-level
cash-flow reconciliation cannot be performed. The engine is generic: it aligns
model and reference values on keys, computes absolute and relative
differences, flags breaches and locates the first divergence.

The one external transaction-level data point available is the sponsor's
disclosure of the Class A-1, A-2, B and C notes outstanding (SRC-003 10-K at
2025-12-31; SRC-006 10-Q at 2026-09-30: $399,000 thousand each).
:data:`PUBLIC_BALANCE_REFERENCES` records those values for the balance check in
notebook B05 — a weak test (no principal was due during the Reinvestment
Period) and stated as such.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from clo_modeler.exceptions import ReconciliationError

PUBLIC_BALANCE_REFERENCES = (
    {
        "as_of": date(2025, 12, 31),
        "classes": ("A-1", "A-2", "B", "C"),
        "principal_outstanding": 399_000_000.0,
        "source": "SRC-003 (MFIC 10-K FY2025, Note 6 'Debt', R26)",
    },
    {
        "as_of": date(2026, 9, 30),
        "classes": ("A-1", "A-2", "B", "C"),
        "principal_outstanding": 399_000_000.0,
        "source": "SRC-006 (MFIC 10-Q Q3 2026, debt table)",
    },
)


class ReconciliationEngine:
    """Compares model values with reference values and explains differences.

    Attributes:
        abs_tolerance: Absolute tolerance in currency units.
        rel_tolerance: Relative tolerance as a decimal fraction.
    """

    def __init__(self, abs_tolerance: float = 1.0, rel_tolerance: float = 1e-6) -> None:
        if abs_tolerance < 0 or rel_tolerance < 0:
            raise ValueError("tolerances must be non-negative")
        self.abs_tolerance = abs_tolerance
        self.rel_tolerance = rel_tolerance

    def compare(
        self,
        model: pd.DataFrame,
        reference: pd.DataFrame,
        keys: tuple[str, ...] = ("period", "item"),
    ) -> pd.DataFrame:
        """Align on ``keys`` and compute differences and breach flags.

        Both frames need the key columns and a ``value`` column. Output columns:
        keys, model, reference, difference, rel_difference, breach, status
        (``ok`` / ``BREACH`` / ``missing_in_model`` / ``missing_in_reference``).
        """
        for frame, label in ((model, "model"), (reference, "reference")):
            missing = [k for k in (*keys, "value") if k not in frame.columns]
            if missing:
                raise ReconciliationError(f"{label} frame lacks columns {missing}")
        merged = pd.merge(
            model[[*keys, "value"]].rename(columns={"value": "model"}),
            reference[[*keys, "value"]].rename(columns={"value": "reference"}),
            on=list(keys),
            how="outer",
        )
        merged["difference"] = merged["model"] - merged["reference"]
        denom = merged["reference"].abs().where(merged["reference"].abs() > 0)
        merged["rel_difference"] = merged["difference"].abs() / denom
        tol = self.abs_tolerance + self.rel_tolerance * merged["reference"].abs()
        merged["breach"] = merged["difference"].abs() > tol
        merged["status"] = "ok"
        merged.loc[merged["breach"], "status"] = "BREACH"
        merged.loc[merged["model"].isna(), "status"] = "missing_in_model"
        merged.loc[merged["reference"].isna(), "status"] = "missing_in_reference"
        merged.loc[merged["status"] != "ok", "breach"] = True
        return merged.sort_values(list(keys)).reset_index(drop=True)

    def identify_first_difference(self, comparison: pd.DataFrame) -> pd.Series | None:
        """Earliest row (by key order) where model and reference diverge.

        Purpose: debugging — the first break usually explains all later ones.
        """
        breaches = comparison[comparison["breach"]]
        return None if breaches.empty else breaches.iloc[0]

    def generate_exception_report(self, comparison: pd.DataFrame, output: Path) -> Path:
        """Write breaches to a CSV (directory created if needed)."""
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        comparison[comparison["breach"]].to_csv(output, index=False)
        return output


__all__ = ["PUBLIC_BALANCE_REFERENCES", "ReconciliationEngine"]
