"""The collateral pool: an ordered collection of ``Loan`` objects."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import date

from clo_modeler.collateral.loan import Loan
from clo_modeler.core.conventions import Money
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.exceptions import StateIntegrityError, not_implemented


class CollateralPool:
    """Container of collateral loans keyed by ``loan_id``.

    Container operations (add, remove, lookup, iteration) are implemented
    infrastructure. Aggregations with a contractual meaning (e.g. Aggregate
    Principal Balance) are NOT STARTED.

    State ownership: owns its ``Loan`` objects.
    """

    __slots__ = ("_loans",)

    def __init__(self, loans: Iterable[Loan] = ()) -> None:
        self._loans: dict[str, Loan] = {}
        for loan in loans:
            self.add_loan(loan)

    # ------------------------------------------------------------ container
    def __len__(self) -> int:
        return len(self._loans)

    def __iter__(self) -> Iterator[Loan]:
        return iter(self._loans.values())

    def __contains__(self, loan_id: object) -> bool:
        return loan_id in self._loans

    def __repr__(self) -> str:
        return f"CollateralPool(n_loans={len(self)})"

    def get(self, loan_id: str) -> Loan:
        """Return the loan with ``loan_id`` (raises ``KeyError`` if absent)."""
        return self._loans[loan_id]

    def add_loan(self, loan: Loan) -> None:
        """Add a loan to the pool (purchase or initial load).

        Inputs: ``Loan``. Output: none. State mutation: yes (pool membership).
        Raises :class:`StateIntegrityError` on a duplicate ``loan_id``.
        Eligibility is *not* checked here — see ``EligibilityTests`` (Phase 6).
        """
        if loan.loan_id in self._loans:
            raise StateIntegrityError(f"loan_id {loan.loan_id!r} already in pool")
        self._loans[loan.loan_id] = loan

    def remove_loan(self, loan_id: str) -> Loan:
        """Remove and return a loan (sale, payoff or write-off).

        Inputs: ``loan_id``. Output: the removed ``Loan``. State mutation: yes.
        Raises :class:`StateIntegrityError` if the loan is not in the pool.
        Proceeds from removal are handled by the caller, not here.
        """
        try:
            return self._loans.pop(loan_id)
        except KeyError:
            raise StateIntegrityError(f"loan_id {loan_id!r} not in pool") from None

    # ------------------------------------------------------------ financial
    def calculate_par_balance(self, *, include_defaulted: bool = False) -> Money:
        """Aggregate principal balance of the pool.

        Purpose: numerator input to OC tests and concentration denominators.
        Inputs: whether defaulted par is included. Output: amount.
        State mutation: none.
        Dependency: indenture definitions of "Aggregate Principal Balance" and
        "Principal Balance" (treatment of defaulted, deferring, discount obligations).
        """
        raise not_implemented(
            "CollateralPool.calculate_par_balance",
            phase=2,
            dependency='Definition of "Aggregate Principal Balance"',
        )

    def aggregate_cashflows(
        self, start: date, end: date, scenario: ScenarioAssumptions, period: int
    ) -> dict[str, Money]:
        """Sum one period's loan-level cash flows into pool-level categories.

        Output: interest, scheduled principal, prepayments, defaults, recoveries.
        State mutation: yes (via each Loan). Dependency: Loan.project_period.
        """
        raise not_implemented(
            "CollateralPool.aggregate_cashflows", phase=2, dependency="Loan.project_period"
        )


__all__ = ["CollateralPool"]
