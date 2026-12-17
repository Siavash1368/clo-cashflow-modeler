"""Collateral Quality Tests (minimum WAS, maximum WARF, maximum WAL, ...).

Supported keys: ``min_was`` (decimal), ``min_wac`` (decimal), ``max_warf``,
``min_warr`` (decimal), ``min_diversity`` (illustrative effective obligors) and
``max_wal`` (years; overridden by an explicit ``wal_limit`` such as the MFIC
"Weighted Average Life Test" schedule).

MFIC uses matrix-based agency tests (Fitch Test Matrix, S&P CDO Monitor) whose
levels depend on manager elections and proprietary models; those are recorded
as unresolved provisions and are not evaluated as contractual tests.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date

from clo_modeler.compliance.metrics import PortfolioMetrics
from clo_modeler.core.results import CheckOutcome

_MIN = {"min_was", "min_wac", "min_warr", "min_diversity"}
_MAX = {"max_warf", "max_wal"}


class CollateralQualityTests:
    """Compares PortfolioMetrics against Collateral Quality Test levels.

    Attributes:
        thresholds: Test key -> threshold.
        source: Contractual citation attached to each outcome.

    State ownership: none.
    """

    def __init__(
        self, thresholds: Mapping[str, float] | None = None, source: str | None = None
    ) -> None:
        self.thresholds: dict[str, float] = dict(thresholds or {})
        unknown = set(self.thresholds) - _MIN - _MAX
        if unknown:
            raise ValueError(f"unsupported quality test keys: {sorted(unknown)}")
        self.source = source

    def evaluate(
        self,
        metrics: PortfolioMetrics,
        as_of: date | None = None,
        wal_limit: float | None = None,
    ) -> list[CheckOutcome]:
        """Evaluate every configured Collateral Quality Test.

        ``wal_limit`` (e.g. from ``DealTerms.wal_test_limit``) adds / overrides
        ``max_wal``. A metric that cannot be computed (``nan``) yields
        ``passed=None``. Output: list of ``CheckOutcome``. State mutation: none.
        """
        thresholds = dict(self.thresholds)
        if wal_limit is not None:
            thresholds["max_wal"] = wal_limit
        values = {
            "min_was": metrics.calculate_was,
            "min_wac": metrics.calculate_wac,
            "max_warf": metrics.calculate_warf,
            "min_warr": metrics.calculate_warr,
            "min_diversity": metrics.calculate_diversity,
        }
        out = []
        for key, threshold in thresholds.items():
            if key == "max_wal":
                if as_of is None:
                    raise ValueError("as_of is required for the WAL test")
                value = metrics.calculate_wal(as_of)
            else:
                value = values[key]()
            if math.isnan(value):
                passed, margin = None, None
            elif key in _MIN:
                passed, margin = value >= threshold, value - threshold
            else:
                passed, margin = value <= threshold, threshold - value
            out.append(
                CheckOutcome(
                    name=key,
                    value=value,
                    threshold=threshold,
                    passed=passed,
                    margin=margin,
                    detail=f"{key}: observed {value:.4f} vs {threshold:.4f}",
                    source=self.source,
                    category="collateral_quality",
                )
            )
        return out


__all__ = ["CollateralQualityTests"]
