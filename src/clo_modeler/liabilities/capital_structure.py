"""The capital structure: tranches ordered by seniority."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence

from clo_modeler.core.conventions import Money
from clo_modeler.exceptions import StateIntegrityError
from clo_modeler.liabilities.tranche import Tranche


class CapitalStructure:
    """Ordered set of tranches (most senior first).

    Contractual subordination (``priority_rank``) is distinct from payment
    priority: the order in which a class is paid is defined by the Priority of
    Payments rules, not by this container.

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

    def copy(self) -> CapitalStructure:
        """Independent copy (each tranche copied)."""
        return CapitalStructure(t.copy() for t in self._tranches)

    def get(self, tranche_id: str) -> Tranche:
        """Return the tranche with ``tranche_id`` (raises ``KeyError``)."""
        for tranche in self._tranches:
            if tranche.tranche_id == tranche_id:
                return tranche
        raise KeyError(tranche_id)

    @property
    def secured(self) -> tuple[Tranche, ...]:
        """Interest-bearing (non-subordinated) classes."""
        return tuple(t for t in self._tranches if not t.terms.is_subordinated)

    @property
    def subordinated(self) -> tuple[Tranche, ...]:
        """Residual / subordinated classes."""
        return tuple(t for t in self._tranches if t.terms.is_subordinated)

    def senior_to_or_pari(self, tranche_id: str) -> tuple[Tranche, ...]:
        """Tranches ranking senior to or pari passu with ``tranche_id`` (inclusive).

        Purpose: identifies the classes in a coverage-test denominator.
        State mutation: none. Pure ordering logic on ``priority_rank``.
        """
        rank = self.get(tranche_id).terms.priority_rank
        return tuple(t for t in self._tranches if t.terms.priority_rank <= rank)

    def outstanding_balance(
        self,
        through_tranche_id: str | None = None,
        *,
        classes: Sequence[str] | None = None,
        include_deferred: bool = True,
    ) -> Money:
        """Aggregate outstanding balance of secured classes.

        ``classes`` (explicit list) takes precedence; otherwise all classes
        senior to or pari passu with ``through_tranche_id``; otherwise all
        secured classes. ``include_deferred`` controls whether capitalised
        Deferred Interest is included (it is in the MFIC OC denominator).
        Subordinated notes are never included. State mutation: none.
        """
        if classes is not None:
            selected = [self.get(c) for c in classes]
        elif through_tranche_id is not None:
            selected = list(self.senior_to_or_pari(through_tranche_id))
        else:
            selected = list(self._tranches)
        total = 0.0
        for t in selected:
            if t.terms.is_subordinated:
                continue
            total += t.state.current_balance if include_deferred else t.state.principal_balance
        return float(total)

    def controlling_class(self) -> str:
        """Most senior secured class with a balance outstanding (MFIC §1.1).

        Falls back to the first subordinated class when all secured classes
        are repaid.
        """
        for t in self.secured:
            if t.state.current_balance > 1e-6:
                return t.tranche_id
        subs = self.subordinated
        return subs[0].tranche_id if subs else self._tranches[-1].tranche_id

    def secured_notes_outstanding(self) -> bool:
        """Whether any secured class still has a balance or unpaid interest."""
        return any(
            t.state.current_balance > 1e-6 or t.state.interest_shortfall > 1e-6
            for t in self.secured
        )


__all__ = ["CapitalStructure"]
