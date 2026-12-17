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

from clo_modeler.core.conventions import Money

if TYPE_CHECKING:  # imported for typing only: avoids core -> collateral import cycles
    from clo_modeler.collateral.pool import CollateralPool
    from clo_modeler.liabilities.accounts import TransactionAccounts
    from clo_modeler.liabilities.capital_structure import CapitalStructure
    from clo_modeler.lifecycle.events import TransactionEvent

LIFECYCLE_PHASES = (
    "reinvestment",
    "amortization",
    "enforcement",
    "redeemed",
    "matured",
)


@dataclass(slots=True)
class TransactionState:
    """Snapshot of everything that changes over the life of the deal (mutable).

    Attributes:
        as_of_date: Date the state describes (closing date or last Payment Date).
        period: Payment period index; ``0`` = closing, ``1`` = first Payment Date.
        pool: Collateral pool (loans and their states).
        capital_structure: Tranches and their states.
        accounts: Transaction account balances.
        in_reinvestment_period: Whether reinvestment is currently permitted.
        reinvestment_terminated: Sticky flag — once the Reinvestment Period ends
            under clauses (i) or (iii) it cannot be reinstated.
        event_of_default: Whether an Event of Default is continuing.
        accelerated: Whether the notes have been accelerated (Enforcement Event).
        terminated: Whether the transaction has been fully redeemed / matured.
        unpaid_fees: Fee or expense name -> amount due but unpaid (carried).
        events: Lifecycle events recorded so far.
        last_determination_date: End of the previous Collection Period.

    State ownership: owns ``pool``, ``capital_structure`` and ``accounts``.
    """

    as_of_date: date
    period: int
    pool: CollateralPool
    capital_structure: CapitalStructure
    accounts: TransactionAccounts
    in_reinvestment_period: bool | None = None
    reinvestment_terminated: bool = False
    event_of_default: bool = False
    accelerated: bool = False
    terminated: bool = False
    unpaid_fees: dict[str, Money] = field(default_factory=dict)
    events: list[TransactionEvent] = field(default_factory=list)
    last_determination_date: date | None = None

    def __post_init__(self) -> None:
        if self.period < 0:
            raise ValueError("period must be >= 0")

    @property
    def lifecycle_phase(self) -> str:
        """Current lifecycle phase label (see ``LIFECYCLE_PHASES``)."""
        if self.terminated:
            return "redeemed"
        if self.accelerated:
            return "enforcement"
        if self.in_reinvestment_period:
            return "reinvestment"
        return "amortization"

    def copy(self) -> TransactionState:
        """Deep-copy the state so a step can return a new state without aliasing.

        Loans, tranches and accounts are copied through their own ``copy``
        methods (immutable terms objects are shared, mutable states are copied),
        so mutating the result never alters ``self``.

        Output: independent ``TransactionState``. State mutation: none.
        """
        return TransactionState(
            as_of_date=self.as_of_date,
            period=self.period,
            pool=self.pool.copy(),
            capital_structure=self.capital_structure.copy(),
            accounts=self.accounts.copy(),
            in_reinvestment_period=self.in_reinvestment_period,
            reinvestment_terminated=self.reinvestment_terminated,
            event_of_default=self.event_of_default,
            accelerated=self.accelerated,
            terminated=self.terminated,
            unpaid_fees=dict(self.unpaid_fees),
            events=list(self.events),
            last_determination_date=self.last_determination_date,
        )

    def total_cash(self) -> Money:
        """Total cash held across all transaction accounts."""
        return self.accounts.total()


__all__ = ["LIFECYCLE_PHASES", "TransactionState"]
