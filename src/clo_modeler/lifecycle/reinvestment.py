"""Reinvestment of principal proceeds during (and possibly after) the reinvestment period."""

from __future__ import annotations

from datetime import date

from clo_modeler.collateral.loan import Loan
from clo_modeler.core.conventions import Money
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.core.state import TransactionState
from clo_modeler.core.terms import DealTerms
from clo_modeler.exceptions import not_implemented


class ReinvestmentManager:
    """Decides whether and how principal proceeds are reinvested.

    State ownership: none — mutates the state passed to ``reinvest``.
    """

    def __init__(self, terms: DealTerms) -> None:
        self.terms = terms

    def is_reinvestment_period(self, as_of: date, state: TransactionState) -> bool:
        """Whether reinvestment is permitted on ``as_of``.

        Output: bool. State mutation: none.
        Dependency: "Reinvestment Period" definition, including early termination
        triggers (Event of Default, manager election, etc.).
        """
        raise not_implemented(
            "ReinvestmentManager.is_reinvestment_period",
            phase=6,
            dependency='"Reinvestment Period" definition',
        )

    def evaluate_purchase(self, candidate: Loan, state: TransactionState) -> bool:
        """Whether a candidate purchase satisfies the Reinvestment Criteria.

        Output: bool. State mutation: none.
        Dependency: Reinvestment Criteria (eligibility, maintain-or-improve tests).
        """
        raise not_implemented(
            "ReinvestmentManager.evaluate_purchase", phase=6, dependency="Reinvestment Criteria"
        )

    def reinvest(
        self, cash: Money, state: TransactionState, scenario: ScenarioAssumptions, as_of: date
    ) -> Money:
        """Purchase assets with ``cash`` under scenario reinvestment assumptions.

        Output: amount invested. State mutation: yes (adds loans, debits accounts).
        Dependency: reinvestment rules; post-reinvestment-period restrictions.
        """
        raise not_implemented(
            "ReinvestmentManager.reinvest", phase=6, dependency="Reinvestment rules"
        )


__all__ = ["ReinvestmentManager"]
