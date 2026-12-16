"""Reconciliation of model output against reference data (e.g. trustee reports)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from clo_modeler.exceptions import not_implemented


class ReconciliationEngine:
    """Compares model values with reference values and explains differences.

    No authentic trustee report has been obtained yet; reconciliation cannot be
    performed until one is (docs/SOURCE_REGISTER.md).

    Attributes:
        abs_tolerance: Absolute tolerance in currency units.
        rel_tolerance: Relative tolerance as a decimal fraction.
    """

    def __init__(self, abs_tolerance: float = 1.0, rel_tolerance: float = 1e-6) -> None:
        self.abs_tolerance = abs_tolerance
        self.rel_tolerance = rel_tolerance

    def compare(self, model: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
        """Align on keys (period, item) and compute differences and breach flags.

        Output: comparison frame. State mutation: none. Phase 8.
        Dependency: reference data schema (trustee report layout).
        """
        raise not_implemented(
            "ReconciliationEngine.compare", phase=8, dependency="Trustee report data"
        )

    def identify_first_difference(self, comparison: pd.DataFrame) -> pd.Series | None:
        """Earliest period / waterfall step where model and reference diverge. Phase 8.

        Purpose: debugging — the first break usually explains all later ones.
        """
        raise not_implemented("ReconciliationEngine.identify_first_difference", phase=8)

    def generate_exception_report(self, comparison: pd.DataFrame, output: Path) -> Path:
        """Write breaches to ``reports/reconciliation`` (not committed). Phase 8."""
        raise not_implemented("ReconciliationEngine.generate_exception_report", phase=8)


__all__ = ["ReconciliationEngine"]
