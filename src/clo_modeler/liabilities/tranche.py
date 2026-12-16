"""Note tranches: immutable terms, mutable state, and the composed ``Tranche``."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from clo_modeler.core.conventions import BasisPoints, DayCountConvention, Money, Rate, RateType
from clo_modeler.exceptions import not_implemented


@dataclass(frozen=True, slots=True)
class TrancheTerms:
    """Contractual terms of one class of notes (immutable).

    Attributes:
        tranche_id: Class designation as in the indenture (e.g. ``"A-1"``). TBD.
        priority_rank: 1 = most senior. Ties allowed for pari passu classes.
        original_balance: Initial aggregate principal amount. TBD.
        rate_type: Fixed or floating.
        spread_bps: Spread over the reference rate (floating). TBD.
        fixed_coupon: Coupon as a decimal (fixed). TBD.
        day_count: Interest day count. TBD.
        is_deferrable: Whether unpaid interest may be deferred/capitalised. TBD.
        is_subordinated: True for the residual / subordinated notes.
        stated_maturity: Stated Maturity. TBD.

    No value may be populated without an indenture section reference.
    """

    tranche_id: str
    priority_rank: int
    original_balance: Money | None = None
    rate_type: RateType = RateType.FLOATING
    spread_bps: BasisPoints | None = None
    fixed_coupon: Rate | None = None
    day_count: DayCountConvention | None = None
    is_deferrable: bool | None = None
    is_subordinated: bool = False
    stated_maturity: date | None = None

    def __post_init__(self) -> None:
        if not self.tranche_id.strip():
            raise ValueError("tranche_id must be non-empty")
        if self.priority_rank < 1:
            raise ValueError("priority_rank must be >= 1")
        if self.original_balance is not None and self.original_balance < 0:
            raise ValueError("original_balance must be non-negative")


@dataclass(slots=True)
class TrancheState:
    """Mutable state of one class of notes.

    Attributes:
        current_balance: Outstanding principal (including capitalised interest if applicable).
        interest_shortfall: Unpaid current interest carried forward (non-deferrable classes).
        deferred_interest: Deferred interest capitalised or carried (deferrable classes).
        cumulative_interest_paid / cumulative_principal_paid: Running totals.
    """

    current_balance: Money
    interest_shortfall: Money = 0.0
    deferred_interest: Money = 0.0
    cumulative_interest_paid: Money = 0.0
    cumulative_principal_paid: Money = 0.0

    def __post_init__(self) -> None:
        if self.current_balance < 0:
            raise ValueError("current_balance must be non-negative")


class Tranche:
    """A class of notes: ``TrancheTerms`` + ``TrancheState`` (composition).

    State ownership: owns its ``TrancheState``.
    """

    __slots__ = ("state", "terms")

    def __init__(self, terms: TrancheTerms, state: TrancheState | None = None) -> None:
        if state is None:
            if terms.original_balance is None:
                raise ValueError(
                    f"Tranche {terms.tranche_id!r}: supply a TrancheState or a verified "
                    "original_balance"
                )
            state = TrancheState(current_balance=terms.original_balance)
        self.terms = terms
        self.state = state

    def __repr__(self) -> str:
        return (
            f"Tranche(tranche_id={self.terms.tranche_id!r}, rank={self.terms.priority_rank}, "
            f"current_balance={self.state.current_balance:,.2f})"
        )

    @property
    def tranche_id(self) -> str:
        """Identifier shortcut."""
        return self.terms.tranche_id

    def accrue_interest(self, start: date, end: date, reference_rate: Rate) -> Money:
        """Interest due for the accrual period ``[start, end)``.

        Output: interest amount due. State mutation: none (due amount only).
        Dependency: note interest rate definition, day count, whether interest
        accrues on deferred interest.
        """
        raise not_implemented(
            "Tranche.accrue_interest", phase=3, dependency="Note Interest Rate and day count"
        )

    def pay_interest(self, amount: Money) -> Money:
        """Apply an interest payment.

        Inputs: cash available for this class's interest. Output: amount used.
        State mutation: reduces shortfall/deferred interest, updates cumulative paid.
        Dependency: order of applying cash to current vs. deferred interest.
        """
        raise not_implemented(
            "Tranche.pay_interest", phase=3, dependency="Interest application order"
        )

    def defer_interest(self, amount: Money) -> None:
        """Record unpaid interest as deferred (deferrable classes only).

        State mutation: increases ``deferred_interest`` and possibly ``current_balance``.
        Dependency: deferral and capitalisation provisions.
        """
        raise not_implemented(
            "Tranche.defer_interest", phase=6, dependency="Deferred interest provisions"
        )

    def pay_principal(self, amount: Money) -> Money:
        """Apply a principal payment.

        Inputs: cash available for principal. Output: amount used (capped at balance).
        State mutation: reduces ``current_balance``.
        Dependency: whether deferred interest is repaid as principal.
        """
        raise not_implemented(
            "Tranche.pay_principal", phase=3, dependency="Principal application rules"
        )


__all__ = ["Tranche", "TrancheState", "TrancheTerms"]
