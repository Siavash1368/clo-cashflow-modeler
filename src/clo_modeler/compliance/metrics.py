"""Portfolio-level weighted-average metrics used by collateral quality tests."""

from __future__ import annotations

from datetime import date

from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.exceptions import not_implemented


class PortfolioMetrics:
    """Computes WAS, WARF, WAL, WARR and diversity for a collateral pool.

    State ownership: none — reads the pool passed in. Each metric is defined by
    the indenture (and rating-agency methodology it incorporates); none may be
    implemented from a generic textbook formula without checking that definition.
    """

    def __init__(self, pool: CollateralPool) -> None:
        self.pool = pool

    def calculate_was(self) -> float:
        """Weighted Average Spread (decimal or bps — confirm indenture convention).

        Dependency: definition of "Weighted Average Spread" (floor benefit? excess
        WAC credit? exclusion of defaulted obligations?).
        """
        raise not_implemented(
            "PortfolioMetrics.calculate_was", phase=4, dependency='"Weighted Average Spread"'
        )

    def calculate_warf(self) -> float:
        """Weighted Average Rating Factor.

        Dependency: rating factor table and rating derivation rules (Moody's
        methodology as incorporated by the indenture).
        """
        raise not_implemented(
            "PortfolioMetrics.calculate_warf", phase=4, dependency="Rating factor table"
        )

    def calculate_wal(self, as_of: date) -> float:
        """Weighted Average Life of the collateral in years, as of ``as_of``.

        Dependency: definition of "Weighted Average Life" and amortization data.
        """
        raise not_implemented(
            "PortfolioMetrics.calculate_wal", phase=4, dependency='"Weighted Average Life"'
        )

    def calculate_warr(self) -> float:
        """Weighted Average Recovery Rate (agency-specific).

        Dependency: recovery-rate matrices incorporated by the indenture.
        """
        raise not_implemented(
            "PortfolioMetrics.calculate_warr", phase=4, dependency="Recovery rate matrices"
        )

    def calculate_diversity(self) -> float:
        """Diversity Score (Moody's industry/obligor diversity).

        Dependency: diversity score table and industry classification.
        """
        raise not_implemented(
            "PortfolioMetrics.calculate_diversity", phase=4, dependency="Diversity score table"
        )


__all__ = ["PortfolioMetrics"]
