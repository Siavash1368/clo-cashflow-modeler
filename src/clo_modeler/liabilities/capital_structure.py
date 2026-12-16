"""The capital structure: tranches ordered by seniority."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from clo_modeler.core.conventions import Money
from clo_modeler.exceptions import StateIntegrityError, not_implemented
from clo_modeler.liabilities.tranche import Tranche


class CapitalStructure:
    """Ordered set of tranches (most senior first).

    Ordering and lookup are implemented infrastructure. Aggregates with a
    contractual meaning (OC-test denominators) are NOT STARTED.

    State ownership: owns its ``Tranche`` objects.
    """

    __slots__ = ("_tranches",)

    def __init__(self, tranches: Iterable[Tranche]) -> None:
        ordered = sorted(tranches, key=lambda t: t.terms.priority_rank)
        ids = [t.tranche_id for t in ordered]
        if len(ids) != len(set(ids)):
            raise StateIntegrityError("duplicate tranche_id in capital structure")
        self._tranches: tuple[Tranche, ...] = tuple(ordered)

    def __len__(self) -> int:
        return len(self._tranches)

    def __iter__(self) -> Iterator[Tranche]:
        return iter(self._tranches)

    def __repr__(self) -> str:
        return f"CapitalStructure({[t.tranche_id for t in self._tranches]})"

    def get(self, tranche_id: str) -> Tranche:
        """Return the tranche with ``tranche_id`` (raises ``KeyError``)."""
        for tranche in self._tranches:
            if tranche.tranche_id == tranche_id:
                return tranche
        raise KeyError(tranche_id)

    def senior_to_or_pari(self, tranche_id: str) -> tuple[Tranche, ...]:
        """Tranches ranking senior to or pari passu with ``tranche_id`` (inclusive).

        Purpose: identifies the classes in a coverage-test denominator.
        State mutation: none. Pure ordering logic on ``priority_rank``.
        """
        rank = self.get(tranche_id).terms.priority_rank
        return tuple(t for t in self._tranches if t.terms.priority_rank <= rank)

    def outstanding_balance(self, through_tranche_id: str | None = None) -> Money:
        """Aggregate outstanding balance, optionally through a given class.

        Output: amount. State mutation: none.
        Dependency: whether deferred interest is included in each test's denominator.
        """
        raise not_implemented(
            "CapitalStructure.outstanding_balance",
            phase=4,
            dependency="Coverage-test denominator definitions",
        )


__all__ = ["CapitalStructure"]
