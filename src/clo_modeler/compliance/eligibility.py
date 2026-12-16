"""Eligibility criteria for collateral obligations."""

from __future__ import annotations

from datetime import date

from clo_modeler.collateral.loan import Loan
from clo_modeler.core.results import CheckOutcome
from clo_modeler.exceptions import not_implemented


class EligibilityTests:
    """Checks a single obligation against the indenture's Eligibility Criteria.

    State ownership: none.
    """

    def evaluate(self, loan: Loan, as_of: date) -> list[CheckOutcome]:
        """Evaluate each eligibility criterion for ``loan``.

        Output: one ``CheckOutcome`` per criterion. State mutation: none.
        Dependency: "Eligibility Criteria" / "Collateral Obligation" definitions.
        """
        raise not_implemented(
            "EligibilityTests.evaluate", phase=6, dependency='"Eligibility Criteria"'
        )

    def is_eligible(self, loan: Loan, as_of: date) -> bool:
        """``True`` only if every criterion passes. Depends on ``evaluate``."""
        raise not_implemented(
            "EligibilityTests.is_eligible", phase=6, dependency='"Eligibility Criteria"'
        )


__all__ = ["EligibilityTests"]
