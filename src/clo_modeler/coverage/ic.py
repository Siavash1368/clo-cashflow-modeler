"""Interest coverage tests.

MFIC (Indenture §1.1 "Interest Coverage Ratio"):

    IC_j = (A - B) / C

A = Collateral Interest Amount (Interest Proceeds received or expected in the
Collection Period, excluding amounts expected from Defaulted Obligations);
B = amounts payable under interest clauses (A) and (B) (taxes, capped
Administrative Expenses, Collateral Management Fee);
C = interest due on class j and each class senior to or pari passu with it
(excluding Deferred Interest but including interest on Deferred Interest).
Applicable from the Determination Date before the second Payment Date
("Interest Coverage Test").
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from clo_modeler.core.conventions import Money, Ratio
from clo_modeler.core.results import CheckOutcome


@dataclass(frozen=True, slots=True)
class ICTest:
    """One class-level Interest Coverage Test.

    Attributes:
        name: Test label as in the indenture (e.g. ``"Class A/B IC"``).
        tranche_id: Most junior class whose interest is in the denominator.
        threshold: Required minimum ratio (decimal). ``None`` = TBD.
        source_section: Indenture section defining this test.
        first_test_period: First payment period at which the test applies.
        classes: Classes whose interest forms the denominator.
        group: Coverage-test group label used by waterfall conditions.
    """

    name: str
    tranche_id: str
    threshold: Ratio | None = None
    source_section: str | None = None
    first_test_period: int = 1
    classes: tuple[str, ...] = ()
    group: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "classes", tuple(self.classes) or (self.tranche_id,))
        if not self.group:
            object.__setattr__(self, "group", self.tranche_id)
        if self.threshold is not None and self.threshold <= 0:
            raise ValueError("IC threshold must be positive")

    def applies(self, period: int) -> bool:
        """Whether the test is applicable in ``period``."""
        return period >= self.first_test_period

    def calculate_ratio(self, interest_available: Money, interest_due: Money) -> Ratio:
        """IC ratio = (interest proceeds - senior expenses) / interest due senior through class.

        ``interest_available`` is the numerator ``A - B`` already net of senior
        amounts. Zero interest due -> ``inf``. State mutation: none.
        """
        if interest_due <= 1e-6:
            return math.inf
        return interest_available / interest_due

    def evaluate(self, interest_available: Money, interest_due: Money, period: int) -> CheckOutcome:
        """Compare the ratio with ``threshold`` if the test applies in ``period``.

        Output: ``CheckOutcome``. State mutation: none.
        """
        ratio = self.calculate_ratio(interest_available, interest_due)
        data = {
            "numerator": interest_available,
            "denominator": interest_due,
            "group": self.group,
            "kind": "IC",
        }
        if self.threshold is None:
            return CheckOutcome(
                self.name,
                ratio,
                None,
                None,
                "threshold TBD",
                source=self.source_section,
                category="coverage",
                data=data,
            )
        if not self.applies(period):
            return CheckOutcome(
                self.name,
                ratio,
                self.threshold,
                None,
                f"not applicable before period {self.first_test_period}",
                source=self.source_section,
                category="coverage",
                data=data,
            )
        if math.isinf(ratio):
            return CheckOutcome(
                self.name,
                ratio,
                self.threshold,
                True,
                "no interest due on the classes (not outstanding)",
                source=self.source_section,
                category="coverage",
                data=data,
            )
        passed = ratio >= self.threshold
        return CheckOutcome(
            name=self.name,
            value=ratio,
            threshold=self.threshold,
            passed=passed,
            margin=ratio - self.threshold,
            detail=(
                f"{interest_available:,.0f} / {interest_due:,.0f} = {ratio:.4%} vs required "
                f"{self.threshold:.2%} ({'pass' if passed else 'FAIL'})"
            ),
            source=self.source_section,
            category="coverage",
            data=data,
        )


__all__ = ["ICTest"]
