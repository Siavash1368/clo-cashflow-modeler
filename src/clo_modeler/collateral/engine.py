"""Collateral-side projection for one payment period."""

from __future__ import annotations

from datetime import date

from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.conventions import Money
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.exceptions import not_implemented


class CollateralCashflowEngine:
    """Projects collateral cash flows and classifies them into proceeds.

    Separates *how much cash the assets generate* (Loan / CollateralPool) from
    *how the indenture classifies that cash* (Interest vs Principal Proceeds).

    State ownership: none — operates on a pool passed in.
    """

    def project_period(
        self,
        pool: CollateralPool,
        start: date,
        end: date,
        scenario: ScenarioAssumptions,
        period: int,
    ) -> dict[str, Money]:
        """Project pool cash flows for ``[start, end)`` under ``scenario``.

        Output: raw cash flow categories. State mutation: yes (pool loans).
        Dependency: Phase 2 Loan methods and scenario-rate conversion.
        """
        raise not_implemented(
            "CollateralCashflowEngine.project_period", phase=2, dependency="Loan cash flows"
        )

    def classify_proceeds(self, raw: dict[str, Money]) -> tuple[dict[str, Money], dict[str, Money]]:
        """Split raw collections into Interest Proceeds and Principal Proceeds.

        Output: ``(interest_proceeds, principal_proceeds)`` maps.
        State mutation: none.
        Dependency: indenture definitions of "Interest Proceeds" and "Principal Proceeds".
        """
        raise not_implemented(
            "CollateralCashflowEngine.classify_proceeds",
            phase=5,
            dependency='Definitions of "Interest Proceeds" / "Principal Proceeds"',
        )


__all__ = ["CollateralCashflowEngine"]
