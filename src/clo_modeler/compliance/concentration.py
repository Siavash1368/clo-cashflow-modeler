"""Concentration limitations (obligor, industry, asset type, ...)."""

from __future__ import annotations

from collections.abc import Mapping

from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.results import CheckOutcome
from clo_modeler.exceptions import not_implemented


class ConcentrationTests:
    """Evaluates the indenture's Concentration Limitations.

    Attributes:
        limits: Mapping from limitation name to threshold (decimal fraction of the
            measurement base). Empty until populated from the indenture with
            section references.

    State ownership: none.
    """

    def __init__(self, limits: Mapping[str, float] | None = None) -> None:
        self.limits: dict[str, float] = dict(limits or {})

    def evaluate(self, pool: CollateralPool) -> list[CheckOutcome]:
        """Evaluate every configured limitation against ``pool``.

        Output: one ``CheckOutcome`` per limitation. State mutation: none.
        Dependency: "Concentration Limitations" definition and measurement base
        (e.g. Collateral Principal Amount).
        """
        raise not_implemented(
            "ConcentrationTests.evaluate", phase=4, dependency='"Concentration Limitations"'
        )

    def evaluate_with_purchase(self, pool: CollateralPool, candidate: object) -> list[CheckOutcome]:
        """Pro-forma evaluation including a candidate purchase (maintain-or-improve).

        Dependency: reinvestment criteria (Phase 6).
        """
        raise not_implemented(
            "ConcentrationTests.evaluate_with_purchase", phase=6, dependency="Reinvestment criteria"
        )


__all__ = ["ConcentrationTests"]
