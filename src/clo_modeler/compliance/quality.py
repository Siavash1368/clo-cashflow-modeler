"""Collateral Quality Tests (minimum WAS, maximum WARF, minimum diversity, ...)."""

from __future__ import annotations

from collections.abc import Mapping

from clo_modeler.compliance.metrics import PortfolioMetrics
from clo_modeler.core.results import CheckOutcome
from clo_modeler.exceptions import not_implemented


class CollateralQualityTests:
    """Compares PortfolioMetrics against contractual Collateral Quality Test levels.

    Attributes:
        thresholds: Test name -> threshold. Empty until verified (some CLOs use a
            ratings-agency matrix rather than single thresholds — TBD).

    State ownership: none.
    """

    def __init__(self, thresholds: Mapping[str, float] | None = None) -> None:
        self.thresholds: dict[str, float] = dict(thresholds or {})

    def evaluate(self, metrics: PortfolioMetrics) -> list[CheckOutcome]:
        """Evaluate every Collateral Quality Test.

        Output: list of ``CheckOutcome``. State mutation: none.
        Dependency: "Collateral Quality Test" definition, test matrices.
        """
        raise not_implemented(
            "CollateralQualityTests.evaluate", phase=4, dependency='"Collateral Quality Test"'
        )


__all__ = ["CollateralQualityTests"]
