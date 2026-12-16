"""Par haircuts applied in the OC-test numerator (Adjusted Collateral Principal Amount)."""

from __future__ import annotations

from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.conventions import Money
from clo_modeler.exceptions import not_implemented


class CollateralAdjustments:
    """Computes the adjusted par used as the OC-test numerator.

    Typical components (to be confirmed against the indenture definition of the
    adjusted collateral amount): CCC/Caa excess haircut, defaulted obligations
    carried at a recovery value, discount obligations at purchase price,
    principal cash. None of these is assumed until verified.

    State ownership: none.
    """

    def __init__(self, pool: CollateralPool) -> None:
        self.pool = pool

    def calculate_ccc_adjustment(self) -> Money:
        """Haircut on CCC/Caa obligations above the excess threshold.

        Dependency: "CCC Excess" / "Caa Excess" definitions, threshold, and the
        market-value ordering rule used to select excess obligations.
        """
        raise not_implemented(
            "CollateralAdjustments.calculate_ccc_adjustment", phase=4, dependency='"CCC Excess"'
        )

    def calculate_defaulted_asset_adjustment(self) -> Money:
        """Reduction from carrying Defaulted Obligations at a recovery-based value.

        Dependency: lesser-of market value / agency recovery rate rule.
        """
        raise not_implemented(
            "CollateralAdjustments.calculate_defaulted_asset_adjustment",
            phase=4,
            dependency="Defaulted Obligation carrying value",
        )

    def calculate_discount_obligation_adjustment(self) -> Money:
        """Reduction from carrying Discount Obligations at purchase price.

        Dependency: "Discount Obligation" definition.
        """
        raise not_implemented(
            "CollateralAdjustments.calculate_discount_obligation_adjustment",
            phase=4,
            dependency='"Discount Obligation"',
        )

    def calculate_adjusted_par(self, principal_cash: Money) -> Money:
        """Adjusted collateral par = par − adjustments + eligible principal cash.

        Inputs: principal cash balance. Output: OC numerator. State mutation: none.
        Dependency: exact composition of the indenture's adjusted amount.
        """
        raise not_implemented(
            "CollateralAdjustments.calculate_adjusted_par",
            phase=4,
            dependency="Adjusted Collateral Principal Amount definition",
        )


__all__ = ["CollateralAdjustments"]
