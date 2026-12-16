"""Overcollateralization (par coverage) tests."""

from __future__ import annotations

from dataclasses import dataclass

from clo_modeler.core.conventions import Money, Ratio
from clo_modeler.core.results import CheckOutcome
from clo_modeler.exceptions import not_implemented


@dataclass(frozen=True, slots=True)
class OCTest:
    """One class-level Overcollateralization Ratio Test.

    Attributes:
        name: Test label as in the indenture (e.g. ``"Class A/B"``). TBD.
        tranche_id: Most junior class included in the denominator.
        threshold: Required minimum ratio (decimal, e.g. 1.25). ``None`` = TBD.
        source_section: Indenture section defining this test.

    State ownership: none — terms of the test only.
    """

    name: str
    tranche_id: str
    threshold: Ratio | None = None
    source_section: str | None = None

    def calculate_ratio(self, adjusted_par: Money, denominator: Money) -> Ratio:
        """OC ratio = adjusted collateral par / outstanding notes (senior through class).

        Inputs: numerator (CollateralAdjustments) and denominator
        (CapitalStructure). Output: ratio. State mutation: none.
        Dependency: numerator/denominator definitions; zero-denominator convention.
        """
        raise not_implemented(
            "OCTest.calculate_ratio", phase=4, dependency="Overcollateralization Ratio definition"
        )

    def evaluate(self, adjusted_par: Money, denominator: Money) -> CheckOutcome:
        """Compare the ratio with ``threshold``.

        Output: ``CheckOutcome`` (``passed=None`` while the threshold is TBD).
        State mutation: none. Consequence of failure (diversion of cash) is
        handled by the waterfall, not here.
        """
        raise not_implemented("OCTest.evaluate", phase=4, dependency="OC test threshold")


__all__ = ["OCTest"]
