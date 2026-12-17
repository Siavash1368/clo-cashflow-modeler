"""Note tranches: immutable terms, mutable state, and the composed ``Tranche``.

Interest bookkeeping (one payment date):

1. ``accrue_interest`` computes the current period's interest
   ``I = (B + S) x r x DCF`` on the outstanding balance ``B`` (which includes
   capitalised Deferred Interest) and, where interest accrues on unpaid
   interest, the carried shortfall ``S``.
2. ``record_interest_due`` adds ``I`` to the interest outstanding.
3. ``pay_interest`` applies cash to the outstanding interest.
4. After the waterfall, unpaid interest on a deferrable class is moved to
   Deferred Interest (``defer_interest``) and capitalised; on a non-deferrable
   class it remains as an interest shortfall (a payment default for the
   classes named in Indenture §5.1(a)).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from types import MappingProxyType

from clo_modeler.core.conventions import (
    BasisPoints,
    DayCountConvention,
    Money,
    Rate,
    RateType,
    bps_to_decimal,
    year_fraction,
)
from clo_modeler.core.provenance import SourceReference
from clo_modeler.exceptions import UnverifiedTermError


def _empty_sources() -> Mapping[str, SourceReference]:
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class TrancheTerms:
    """Contractual terms of one class of notes (immutable).

    Attributes:
        tranche_id: Class designation as in the indenture (e.g. ``"A-1"``).
        priority_rank: 1 = most senior. Ties allowed for pari passu classes.
        original_balance: Initial aggregate principal amount.
        rate_type: Fixed or floating.
        spread_bps: Spread over the reference rate (floating).
        fixed_coupon: Coupon as a decimal (fixed).
        day_count: Interest day count.
        is_deferrable: Whether unpaid interest may be deferred/capitalised.
        is_subordinated: True for the residual / subordinated notes.
        stated_maturity: Stated Maturity.
        reference_rate_floor: Floor on the Benchmark (MFIC: zero, §1.1 "Benchmark").
        interest_on_unpaid_interest: Whether unpaid (defaulted) interest itself
            accrues interest at the note rate (MFIC §2.7(a)).
        sources: Field name -> :class:`SourceReference`.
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
    reference_rate_floor: Rate | None = None
    interest_on_unpaid_interest: bool = True
    sources: Mapping[str, SourceReference] = field(default_factory=_empty_sources)

    def __post_init__(self) -> None:
        if not self.tranche_id.strip():
            raise ValueError("tranche_id must be non-empty")
        if self.priority_rank < 1:
            raise ValueError("priority_rank must be >= 1")
        if self.original_balance is not None and self.original_balance < 0:
            raise ValueError("original_balance must be non-negative")
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))


@dataclass(slots=True)
class TrancheState:
    """Mutable state of one class of notes.

    Attributes:
        current_balance: Outstanding Aggregate Outstanding Amount, including
            capitalised Deferred Interest.
        interest_shortfall: Interest due but unpaid (current period interest is
            added here before the waterfall; any remainder after the waterfall
            is a carried shortfall for non-deferrable classes).
        deferred_interest: Deferred Interest included in ``current_balance``.
        cumulative_*: Running totals.
    """

    current_balance: Money
    interest_shortfall: Money = 0.0
    deferred_interest: Money = 0.0
    cumulative_interest_paid: Money = 0.0
    cumulative_principal_paid: Money = 0.0
    cumulative_deferred_interest: Money = 0.0
    cumulative_deferred_interest_paid: Money = 0.0
    cumulative_residual_paid: Money = 0.0

    def __post_init__(self) -> None:
        if self.current_balance < 0:
            raise ValueError("current_balance must be non-negative")
        if self.deferred_interest > self.current_balance + 1e-6:
            raise ValueError("deferred_interest cannot exceed current_balance")

    @property
    def principal_balance(self) -> Money:
        """Outstanding principal excluding capitalised Deferred Interest."""
        return max(self.current_balance - self.deferred_interest, 0.0)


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

    def copy(self) -> Tranche:
        """Independent copy (terms shared, state copied)."""
        s = self.state
        return Tranche(
            self.terms,
            TrancheState(
                current_balance=s.current_balance,
                interest_shortfall=s.interest_shortfall,
                deferred_interest=s.deferred_interest,
                cumulative_interest_paid=s.cumulative_interest_paid,
                cumulative_principal_paid=s.cumulative_principal_paid,
                cumulative_deferred_interest=s.cumulative_deferred_interest,
                cumulative_deferred_interest_paid=s.cumulative_deferred_interest_paid,
                cumulative_residual_paid=s.cumulative_residual_paid,
            ),
        )

    def bond_factor(self) -> float:
        """Current balance / original balance (``nan`` if original unknown or zero)."""
        original = self.terms.original_balance
        return self.state.current_balance / original if original else float("nan")

    def interest_rate(self, reference_rate: Rate) -> Rate:
        """Note Interest Rate: ``max(Benchmark, floor) + spread`` or the fixed coupon.

        Subordinated notes bear no stated interest (return 0).
        Raises :class:`UnverifiedTermError` when the spread/coupon is missing.
        """
        t = self.terms
        if t.is_subordinated:
            return 0.0
        if t.rate_type is RateType.FIXED:
            if t.fixed_coupon is None:
                raise UnverifiedTermError(f"tranche {t.tranche_id}: fixed_coupon is TBD")
            return t.fixed_coupon
        if t.spread_bps is None:
            raise UnverifiedTermError(f"tranche {t.tranche_id}: spread_bps is TBD")
        base = (
            reference_rate
            if t.reference_rate_floor is None
            else max(reference_rate, t.reference_rate_floor)
        )
        return base + bps_to_decimal(t.spread_bps)

    def accrue_interest(self, start: date, end: date, reference_rate: Rate) -> Money:
        """Interest due for the Interest Accrual Period ``[start, end)``.

        ``I = (B + S) x r x DCF`` where ``B`` is the balance at the start of the
        period (including capitalised Deferred Interest — interest accrues on
        Deferred Interest, MFIC §2.7(a)) and ``S`` the unpaid interest carried
        from earlier periods when ``interest_on_unpaid_interest`` is set.
        Output: amount due. State mutation: none.
        """
        if self.terms.is_subordinated:
            return 0.0
        if self.terms.day_count is None:
            raise UnverifiedTermError(f"tranche {self.tranche_id}: day_count is TBD")
        base = self.state.current_balance
        if self.terms.interest_on_unpaid_interest:
            base += self.state.interest_shortfall
        dcf = year_fraction(start, end, self.terms.day_count)
        return base * self.interest_rate(reference_rate) * dcf

    def record_interest_due(self, amount: Money) -> None:
        """Add the current period's interest to the interest outstanding."""
        if amount < 0:
            raise ValueError("interest due must be non-negative")
        self.state.interest_shortfall += amount

    def pay_interest(self, amount: Money) -> Money:
        """Apply an interest payment.

        Inputs: cash available for this class's interest. Output: amount used
        (capped at the interest outstanding — current plus defaulted interest).
        State mutation: reduces ``interest_shortfall``, updates cumulative paid.
        """
        if amount < 0:
            raise ValueError("payment must be non-negative")
        paid = min(amount, self.state.interest_shortfall)
        self.state.interest_shortfall -= paid
        if self.state.interest_shortfall < 1e-9:
            self.state.interest_shortfall = 0.0
        self.state.cumulative_interest_paid += paid
        return paid

    def defer_interest(self, amount: Money | None = None) -> Money:
        """Record unpaid interest as Deferred Interest (deferrable classes only).

        ``amount=None`` defers all interest outstanding. Deferred Interest is
        capitalised into ``current_balance`` (it is included in the OC
        denominator and bears interest, MFIC §1.1 "Overcollateralization
        Ratio", §2.7(a)). Returns the amount deferred.
        State mutation: increases ``deferred_interest`` and ``current_balance``.
        """
        if not self.terms.is_deferrable:
            raise UnverifiedTermError(
                f"tranche {self.tranche_id} is not deferrable (or deferral is unverified)"
            )
        amount = self.state.interest_shortfall if amount is None else amount
        amount = min(max(amount, 0.0), self.state.interest_shortfall)
        self.state.interest_shortfall -= amount
        self.state.deferred_interest += amount
        self.state.current_balance += amount
        self.state.cumulative_deferred_interest += amount
        return amount

    def pay_deferred_interest(self, amount: Money) -> Money:
        """Repay previously Deferred Interest; return the amount applied."""
        if amount < 0:
            raise ValueError("payment must be non-negative")
        paid = min(amount, self.state.deferred_interest)
        self.state.deferred_interest -= paid
        self.state.current_balance -= paid
        self.state.cumulative_deferred_interest_paid += paid
        return paid

    def pay_principal(self, amount: Money) -> Money:
        """Apply a principal payment.

        Inputs: cash available for principal. Output: amount used, capped at
        the principal balance excluding Deferred Interest (Deferred Interest is
        repaid through :meth:`pay_deferred_interest`).
        State mutation: reduces ``current_balance``.
        """
        if amount < 0:
            raise ValueError("payment must be non-negative")
        paid = min(amount, self.state.principal_balance)
        self.state.current_balance -= paid
        if self.state.current_balance < 1e-9:
            self.state.current_balance = 0.0
        self.state.cumulative_principal_paid += paid
        return paid

    def pay_residual(self, amount: Money) -> Money:
        """Record a distribution to a subordinated class (no cap)."""
        if amount < 0:
            raise ValueError("payment must be non-negative")
        self.state.cumulative_residual_paid += amount
        return amount


__all__ = ["Tranche", "TrancheState", "TrancheTerms"]
