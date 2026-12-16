"""Financial invariants that must hold regardless of contractual detail."""

from __future__ import annotations

from clo_modeler.core.conventions import Money
from clo_modeler.core.results import CheckOutcome, PeriodCashflows
from clo_modeler.core.state import TransactionState
from clo_modeler.exceptions import not_implemented

DEFAULT_TOLERANCE: Money = 0.01
"""Absolute tolerance (USD) for conservation checks. Provisional — ASSUMPTIONS A-002."""


class FinancialValidator:
    """Checks model-internal accounting identities each period.

    These checks are independent of the indenture's priorities: cash cannot be
    created or destroyed, balances cannot go negative, and roll-forwards must tie.

    Attributes:
        tolerance: Absolute currency tolerance.
    """

    def __init__(self, tolerance: Money = DEFAULT_TOLERANCE) -> None:
        if tolerance < 0:
            raise ValueError("tolerance must be non-negative")
        self.tolerance = tolerance

    def check_cash_conservation(self, period: PeriodCashflows) -> CheckOutcome:
        """Sources of cash == uses of cash + retained cash, within tolerance.

        Inputs: one period's cash flows. Output: ``CheckOutcome``. State mutation: none.
        Dependency: PeriodCashflows.total_sources / total_uses (Phase 5).
        """
        raise not_implemented(
            "FinancialValidator.check_cash_conservation", phase=8, dependency="Phase 5 outputs"
        )

    def check_collateral_balances(
        self, before: TransactionState, after: TransactionState, period: PeriodCashflows
    ) -> CheckOutcome:
        """Par roll-forward: opening − principal received − defaults + purchases == closing.

        State mutation: none. Dependency: Phase 2/6 collateral accounting.
        """
        raise not_implemented(
            "FinancialValidator.check_collateral_balances", phase=8, dependency="Par roll-forward"
        )

    def check_tranche_balances(
        self, before: TransactionState, after: TransactionState, period: PeriodCashflows
    ) -> CheckOutcome:
        """Note roll-forward: opening − principal paid + capitalised interest == closing.

        State mutation: none. Dependency: Phase 3/6 tranche accounting.
        """
        raise not_implemented(
            "FinancialValidator.check_tranche_balances", phase=8, dependency="Note roll-forward"
        )


__all__ = ["DEFAULT_TOLERANCE", "FinancialValidator"]
