"""Security-level analytics on projected tranche cash flows."""

from __future__ import annotations

from clo_modeler.core.results import SimulationResult
from clo_modeler.exceptions import not_implemented


class TrancheAnalytics:
    """Yield, WAL, duration and loss metrics for one tranche of a simulation.

    No credit rating assignment is performed or planned.

    Attributes:
        result: Simulation output.
        tranche_id: Tranche to analyse.
    """

    def __init__(self, result: SimulationResult, tranche_id: str) -> None:
        self.result = result
        self.tranche_id = tranche_id

    def weighted_average_life(self) -> float:
        """Principal-weighted average time to repayment, in years. Phase 10."""
        raise not_implemented("TrancheAnalytics.weighted_average_life", phase=10)

    def yield_to_maturity(self, price: float) -> float:
        """Internal rate of return at ``price`` (fraction of par). Phase 10.

        Dependency: compounding convention; settlement date.
        """
        raise not_implemented("TrancheAnalytics.yield_to_maturity", phase=10)

    def discount_margin(self, price: float) -> float:
        """Spread over the projected reference curve equating PV to price. Phase 10."""
        raise not_implemented("TrancheAnalytics.discount_margin", phase=10)

    def modified_duration(self, price: float) -> float:
        """Price sensitivity to yield. Phase 10."""
        raise not_implemented("TrancheAnalytics.modified_duration", phase=10)

    def principal_loss(self) -> float:
        """Unrecovered principal as a fraction of original balance. Phase 10."""
        raise not_implemented("TrancheAnalytics.principal_loss", phase=10)


__all__ = ["TrancheAnalytics"]
