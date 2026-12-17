"""Coverage-test evaluation and pro-forma cure amounts.

The waterfall clauses that respond to a coverage-test failure (MFIC interest
clauses (F), (H), (K); principal clauses (B), (D), (G)) pay "in accordance with
the Note Payment Sequence to the extent necessary to cause all [group]
Coverage Tests ... to be satisfied on a pro forma basis". The required amount
is found here by a monotone bisection over a *dry run* of the Note Payment
Sequence on a copy of the capital structure:

* OC tests are recomputed with the post-paydown denominators. When the cure is
  paid from Principal Proceeds held as cash (which are part of the Adjusted
  Collateral Principal Amount), the numerator falls by the cash paid; when it
  is paid from Interest Proceeds the numerator is unchanged.
* IC tests are recomputed with each class's current interest scaled by its
  post-/pre-paydown balance ratio (pro-forma convention, docs/ASSUMPTIONS.md
  A-015).

If the group cannot be cured with the cash available, all available cash is
applied.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from clo_modeler.core.conventions import Money
from clo_modeler.core.results import CheckOutcome
from clo_modeler.coverage.ic import ICTest
from clo_modeler.coverage.oc import OCTest
from clo_modeler.liabilities.capital_structure import CapitalStructure
from clo_modeler.liabilities.payment_sequence import (
    amount_outstanding,
    apply_note_payment_sequence,
)

CURE_TOLERANCE = 0.01


@dataclass(frozen=True, slots=True)
class CoverageInputs:
    """Determination-date inputs to the coverage tests.

    Attributes:
        adjusted_par: Adjusted Collateral Principal Amount (OC numerator).
        collateral_interest: Collateral Interest Amount ("A").
        senior_expenses: Amounts payable under interest clauses (A) and (B) ("B").
        interest_due: Current-period interest due by tranche (for "C").
    """

    adjusted_par: Money
    collateral_interest: Money
    senior_expenses: Money
    interest_due: Mapping[str, Money] = field(default_factory=dict)

    @property
    def ic_numerator(self) -> Money:
        """``A - B``."""
        return self.collateral_interest - self.senior_expenses


class CoverageCalculator:
    """Evaluates OC/IC tests and computes pro-forma cure amounts.

    Attributes:
        oc_tests / ic_tests: Coverage tests.
        sequence: Note Payment Sequence used for cures.

    State ownership: none (works on copies for dry runs).
    """

    def __init__(
        self,
        oc_tests: Sequence[OCTest],
        ic_tests: Sequence[ICTest],
        sequence: Sequence[tuple[str, str]],
    ) -> None:
        self.oc_tests = tuple(oc_tests)
        self.ic_tests = tuple(ic_tests)
        self.sequence = tuple(sequence)

    @property
    def groups(self) -> tuple[str, ...]:
        """Coverage-test group labels in order of first appearance."""
        seen: list[str] = []
        tests: tuple[OCTest | ICTest, ...] = (*self.oc_tests, *self.ic_tests)
        for test in tests:
            if test.group not in seen:
                seen.append(test.group)
        return tuple(seen)

    # ------------------------------------------------------------ evaluate
    def _outcomes(
        self,
        cs: CapitalStructure,
        inputs: CoverageInputs,
        period: int,
        *,
        numerator_reduction: Money = 0.0,
        interest_scale: Mapping[str, float] | None = None,
        groups: Sequence[str] | None = None,
    ) -> list[CheckOutcome]:
        out: list[CheckOutcome] = []
        for oc in self.oc_tests:
            if groups is not None and oc.group not in groups:
                continue
            denominator = cs.outstanding_balance(classes=oc.classes, include_deferred=True)
            out.append(oc.evaluate(inputs.adjusted_par - numerator_reduction, denominator, period))
        for ic in self.ic_tests:
            if groups is not None and ic.group not in groups:
                continue
            due = 0.0
            for tid in ic.classes:
                scale = 1.0 if interest_scale is None else interest_scale.get(tid, 1.0)
                due += inputs.interest_due.get(tid, 0.0) * scale
            out.append(ic.evaluate(inputs.ic_numerator, due, period))
        return out

    def evaluate(
        self, cs: CapitalStructure, inputs: CoverageInputs, period: int
    ) -> list[CheckOutcome]:
        """All coverage outcomes as of the Determination Date (no paydown)."""
        return self._outcomes(cs, inputs, period)

    @staticmethod
    def failing_groups(outcomes: Sequence[CheckOutcome]) -> set[str]:
        """Groups with at least one applicable test that failed."""
        return {str(c.data.get("group")) for c in outcomes if c.passed is False}

    # -------------------------------------------------------------- cures
    def _group_passes_after(
        self,
        cs: CapitalStructure,
        inputs: CoverageInputs,
        group: str,
        period: int,
        paydown: Money,
        numerator_reduces: bool,
    ) -> bool:
        trial = cs.copy()
        before = {t.tranche_id: t.state.current_balance for t in trial}
        unused, _ = apply_note_payment_sequence(trial, self.sequence, paydown)
        paid = paydown - unused
        scale = {
            tid: (trial.get(tid).state.current_balance / bal if bal > 0 else 0.0)
            for tid, bal in before.items()
        }
        outcomes = self._outcomes(
            trial,
            inputs,
            period,
            numerator_reduction=paid if numerator_reduces else 0.0,
            interest_scale=scale,
            groups=[group],
        )
        return all(c.passed is not False for c in outcomes)

    def cure_amount(
        self,
        cs: CapitalStructure,
        inputs: CoverageInputs,
        group: str,
        period: int,
        available: Money,
        *,
        numerator_reduces: bool = False,
    ) -> Money:
        """Smallest Note-Payment-Sequence paydown (<= ``available``) curing ``group``.

        Returns 0 if the group already passes (or no test applies), and
        ``min(available, sequence capacity)`` if it cannot be cured.
        Bisection tolerance: one cent. State mutation: none.
        """
        if available <= 0:
            return 0.0
        if self._group_passes_after(cs, inputs, group, period, 0.0, numerator_reduces):
            return 0.0
        cap = min(available, amount_outstanding(cs, self.sequence))
        if not self._group_passes_after(cs, inputs, group, period, cap, numerator_reduces):
            return cap
        lo, hi = 0.0, cap
        while hi - lo > CURE_TOLERANCE:
            mid = 0.5 * (lo + hi)
            if self._group_passes_after(cs, inputs, group, period, mid, numerator_reduces):
                hi = mid
            else:
                lo = mid
        return hi


__all__ = ["CURE_TOLERANCE", "CoverageCalculator", "CoverageInputs"]
