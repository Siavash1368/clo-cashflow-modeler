"""Mutable transaction state at a point in time.

:class:`TransactionState` is the single object the engine advances from one
payment period to the next::

    next_state, period_cashflows = engine.step(state, terms, scenario)

It *owns* (by composition) the collateral pool, the capital structure and the
transaction accounts. Contractual terms are never stored here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

from clo_modeler.exceptions import not_implemented

if TYPE_CHECKING:  # imported for typing only: avoids core -> collateral import cycles
    from clo_modeler.collateral.pool import CollateralPool
    from clo_modeler.liabilities.accounts import TransactionAccounts
    from clo_modeler.liabilities.capital_structure import CapitalStructure
    from clo_modeler.lifecycle.events import TransactionEvent


@dataclass(slots=True)
class TransactionState:
    """Snapshot of everything that changes over the life of the deal (mutable).

    Attributes:
        as_of_date: Date the state describes (a Determination or Payment Date).
        period: Payment period index; ``0`` = closing, ``1`` = first Payment Date.
        pool: Collateral pool (loans and their states).
        capital_structure: Tranches and their states.
        accounts: Transaction account balances.
        in_reinvestment_period: Whether reinvestment is currently permitted.
        event_of_default: Whether an Event of Default is continuing.
        events: Lifecycle events recorded so far.

    State ownership: owns ``pool``, ``capital_structure`` and ``accounts``.
    """

    as_of_date: date
    period: int
    pool: CollateralPool
    capital_structure: CapitalStructure
    accounts: TransactionAccounts
    in_reinvestment_period: bool | None = None
    event_of_default: bool = False
    events: list[TransactionEvent] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.period < 0:
            raise ValueError("period must be >= 0")

    def copy(self) -> TransactionState:
        """Deep-copy the state so a step can return a new state without aliasing.

        Purpose: keep ``engine.step`` free of hidden mutation of the caller's state.
        Output: independent ``TransactionState``. State mutation: none.
        Dependency: copy semantics of Loan/Tranche/Accounts (Phase 7).
        """
        raise not_implemented(
            "TransactionState.copy", phase=7, dependency="Final state object graph"
        )


__all__ = ["TransactionState"]
