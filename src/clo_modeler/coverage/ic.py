"""Interest coverage tests."""

from __future__ import annotations

from dataclasses import dataclass

from clo_modeler.core.conventions import Money, Ratio
from clo_modeler.core.results import CheckOutcome
from clo_modeler.exceptions import not_implemented


@dataclass(frozen=True, slots=True)
class ICTest:
    """One class-level Interest Coverage Test.

    Attributes:
        name: Test label as in the indenture. TBD.
        tranche_id: Most junior class whose interest is in the denominator.
        threshold: Required minimum ratio (decimal). ``None`` = TBD.
        source_section: Indenture section defining this test.
        first_test_period: First payment period at which the test applies (often
            not the first period). ``None`` = TBD.
    """

    name: str
    tranche_id: str
    threshold: Ratio | None = None
    source_section: str | None = None
    first_test_period: int | None = None

    def calculate_ratio(self, interest_available: Money, interest_due: Money) -> Ratio:
        """IC ratio = (interest proceeds − senior expenses) / interest due senior through class.

        Output: ratio. State mutation: none.
        Dependency: which senior amounts are deducted from the numerator.
        """
        raise not_implemented(
            "ICTest.calculate_ratio", phase=4, dependency="Interest Coverage Ratio definition"
        )

    def evaluate(self, interest_available: Money, interest_due: Money, period: int) -> CheckOutcome:
        """Compare the ratio with ``threshold`` if the test applies in ``period``.

        Output: ``CheckOutcome``. State mutation: none.
        """
        raise not_implemented("ICTest.evaluate", phase=4, dependency="IC test threshold and timing")


__all__ = ["ICTest"]
