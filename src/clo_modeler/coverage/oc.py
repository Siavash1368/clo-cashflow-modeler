"""Overcollateralization (par coverage) tests.

MFIC (Indenture §1.1 "Overcollateralization Ratio"):

    OC_j = Adjusted Collateral Principal Amount
           / Aggregate Outstanding Amount of class j and each Priority Class
             (including unpaid Deferred Interest on Classes C and D)

The test is satisfied if ``OC_j >= Required OC Ratio`` or the classes are no
longer outstanding.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from clo_modeler.core.conventions import Money, Ratio
from clo_modeler.core.results import CheckOutcome


@dataclass(frozen=True, slots=True)
class OCTest:
    """One class-level Overcollateralization Ratio Test.

    Attributes:
        name: Test label (e.g. ``"Class A/B OC"``).
        tranche_id: Most junior class included in the denominator.
        threshold: Required minimum ratio (decimal, e.g. 1.371). ``None`` = TBD.
        source_section: Indenture section defining this test.
        classes: Classes whose balances form the denominator.
        group: Coverage-test group label used by waterfall conditions
            (e.g. ``"A/B"`` for the "Class A/B Coverage Tests").
        first_test_period: First payment period at which the test applies.

    State ownership: none — terms of the test only.
    """

    name: str
    tranche_id: str
    threshold: Ratio | None = None
    source_section: str | None = None
    classes: tuple[str, ...] = ()
    group: str = ""
    first_test_period: int = 1

    def __post_init__(self) -> None:
        object.__setattr__(self, "classes", tuple(self.classes) or (self.tranche_id,))
        if not self.group:
            object.__setattr__(self, "group", self.tranche_id)
        if self.threshold is not None and self.threshold <= 0:
            raise ValueError("OC threshold must be positive")

    def applies(self, period: int) -> bool:
        """Whether the test is applicable in ``period``."""
        return period >= self.first_test_period

    def calculate_ratio(self, adjusted_par: Money, denominator: Money) -> Ratio:
        """OC ratio = adjusted collateral par / outstanding notes (senior through class).

        A zero (or negative) denominator means the classes are no longer
        outstanding; the ratio is reported as ``inf``. State mutation: none.
        """
        if denominator <= 1e-6:
            return math.inf
        return adjusted_par / denominator

    def cure_amount(
        self, adjusted_par: Money, denominator: Money, *, numerator_reduces: bool = False
    ) -> Money:
        """Note principal paydown needed to restore the required ratio.

        * Paid from Interest Proceeds (numerator unchanged):
          ``P = max(0, D - A / OC_req)``.
        * Paid from Principal Proceeds held as cash in the numerator (both
          numerator and denominator fall by ``P``):
          ``P = max(0, (OC_req * D - A) / (OC_req - 1))``.

        Valid only for a single paydown sequence applied to denominator classes;
        the waterfall uses :class:`clo_modeler.coverage.calculator.CoverageCalculator`
        for the exact pro-forma amount through the Note Payment Sequence.
        """
        if self.threshold is None:
            return 0.0
        req = self.threshold
        if denominator <= 1e-6 or adjusted_par >= req * denominator:
            return 0.0
        if numerator_reduces:
            if req <= 1.0:
                return denominator
            return min(max((req * denominator - adjusted_par) / (req - 1.0), 0.0), denominator)
        return min(max(denominator - adjusted_par / req, 0.0), denominator)

    def breach_amount(self, adjusted_par: Money, denominator: Money) -> Money:
        """Additional adjusted par needed to pass (``OC_req x D - A``, floored at 0)."""
        if self.threshold is None:
            return 0.0
        return max(self.threshold * denominator - adjusted_par, 0.0)

    def evaluate(
        self, adjusted_par: Money, denominator: Money, period: int | None = None
    ) -> CheckOutcome:
        """Compare the ratio with ``threshold``.

        Output: ``CheckOutcome`` (``passed=None`` while the threshold is TBD or
        the test is not yet applicable). State mutation: none. Consequence of
        failure (diversion of cash) is handled by the waterfall, not here.
        """
        ratio = self.calculate_ratio(adjusted_par, denominator)
        data = {
            "numerator": adjusted_par,
            "denominator": denominator,
            "cure_amount_interest": self.cure_amount(adjusted_par, denominator),
            "breach_amount": self.breach_amount(adjusted_par, denominator),
            "group": self.group,
            "kind": "OC",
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
        if period is not None and not self.applies(period):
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
                "classes no longer outstanding",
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
                f"{adjusted_par:,.0f} / {denominator:,.0f} = {ratio:.4%} vs required "
                f"{self.threshold:.2%} ({'pass' if passed else 'FAIL'})"
            ),
            source=self.source_section,
            category="coverage",
            data=data,
        )


__all__ = ["OCTest"]
