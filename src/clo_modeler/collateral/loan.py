"""Collateral loans: immutable terms, mutable state, and the composed ``Loan``.

A ``Loan`` is ``LoanTerms`` (what the credit agreement says) plus ``LoanState``
(what has happened to it). Behaviour lives on ``Loan``; neither part inherits
from the other.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from clo_modeler.core.conventions import BasisPoints, DayCountConvention, Money, Rate, RateType
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.exceptions import not_implemented


@dataclass(frozen=True, slots=True)
class LoanTerms:
    """Contractual terms of one collateral obligation (immutable).

    Attributes:
        loan_id: Unique identifier within the pool (e.g. LoanX ID or internal key).
        obligor: Obligor (borrower) name.
        original_par: Par amount purchased at closing / acquisition.
        maturity_date: Final maturity of the obligation.
        rate_type: Fixed or floating.
        spread_bps: Margin over the reference rate, in basis points (floating only).
        fixed_coupon: Coupon as a decimal fraction (fixed only).
        reference_rate_floor: Floor on the reference rate as a decimal, if any.
        day_count: Day count convention.
        payment_frequency_months: Months between scheduled payments.
        industry: Industry classification (e.g. Moody's / S&P industry) for concentration tests.
        rating_moodys / rating_sp: Ratings used by collateral quality tests.
        is_senior_secured: Lien status used by concentration tests.
        amortization: Scheduled amortization as ``(date, amount)`` pairs, if known.

    Contractual dependency: which attributes the indenture's tests require is
    confirmed in Phase 1 (docs/DATA_DICTIONARY.md).
    """

    loan_id: str
    obligor: str
    original_par: Money
    maturity_date: date
    rate_type: RateType = RateType.FLOATING
    spread_bps: BasisPoints | None = None
    fixed_coupon: Rate | None = None
    reference_rate_floor: Rate | None = None
    day_count: DayCountConvention | None = None
    payment_frequency_months: int | None = None
    industry: str | None = None
    rating_moodys: str | None = None
    rating_sp: str | None = None
    is_senior_secured: bool | None = None
    amortization: tuple[tuple[date, Money], ...] = ()

    def __post_init__(self) -> None:
        """Structural checks only."""
        if not self.loan_id.strip():
            raise ValueError("loan_id must be non-empty")
        if self.original_par < 0:
            raise ValueError("original_par must be non-negative")
        if self.rate_type is RateType.FIXED and self.spread_bps is not None:
            raise ValueError("a fixed-rate loan must not carry spread_bps")
        if self.rate_type is RateType.FLOATING and self.fixed_coupon is not None:
            raise ValueError("a floating-rate loan must not carry fixed_coupon")


@dataclass(slots=True)
class LoanState:
    """Mutable state of one collateral obligation.

    Attributes:
        current_par: Outstanding principal balance.
        accrued_interest: Interest accrued but not yet received.
        is_defaulted: Whether the obligation is a Defaulted Obligation (definition TBD).
        default_date: Date of default, if any.
        defaulted_par: Par outstanding at default awaiting recovery.
        market_price: Latest price as a fraction of par (used by some adjustments).
        current_rating_moodys / current_rating_sp: Ratings as of the state date.
    """

    current_par: Money
    accrued_interest: Money = 0.0
    is_defaulted: bool = False
    default_date: date | None = None
    defaulted_par: Money = 0.0
    market_price: float | None = None
    current_rating_moodys: str | None = None
    current_rating_sp: str | None = None

    def __post_init__(self) -> None:
        if self.current_par < 0:
            raise ValueError("current_par must be non-negative")


class Loan:
    """A collateral obligation: ``LoanTerms`` + ``LoanState`` (composition).

    State ownership: owns its ``LoanState``; ``terms`` is shared and immutable.
    """

    __slots__ = ("state", "terms")

    def __init__(self, terms: LoanTerms, state: LoanState | None = None) -> None:
        self.terms = terms
        self.state = state if state is not None else LoanState(current_par=terms.original_par)

    def __repr__(self) -> str:
        return (
            f"Loan(loan_id={self.terms.loan_id!r}, obligor={self.terms.obligor!r}, "
            f"current_par={self.state.current_par:,.2f}, defaulted={self.state.is_defaulted})"
        )

    @property
    def loan_id(self) -> str:
        """Identifier shortcut."""
        return self.terms.loan_id

    # -------------------------------------------------------------- financial
    def coupon_rate(self, reference_rate: Rate) -> Rate:
        """All-in annual coupon for the accrual period.

        Purpose: floating = max(reference rate, floor) + spread; fixed = coupon.
        Inputs: projected reference rate (decimal). Output: decimal annual rate.
        State mutation: none.
        Dependency: floor mechanics and reference-rate definition in the credit
        agreement (not available — loan tape not yet obtained).
        """
        raise not_implemented(
            "Loan.coupon_rate", phase=2, dependency="Loan-level floor and reference-rate terms"
        )

    def accrue_interest(self, start: date, end: date, reference_rate: Rate) -> Money:
        """Interest earned on current par over ``[start, end)``.

        Purpose: collateral interest income for the period.
        Inputs: accrual start/end dates and reference rate. Output: interest amount.
        State mutation: increases ``state.accrued_interest`` (design TBD in Phase 2).
        Dependency: day count convention; treatment of defaulted assets (no accrual?).
        """
        raise not_implemented(
            "Loan.accrue_interest", phase=2, dependency="Day count and coupon definition"
        )

    def calculate_scheduled_principal(self, start: date, end: date) -> Money:
        """Scheduled amortization and maturity principal due in ``[start, end)``.

        Inputs: period dates. Output: scheduled principal amount.
        State mutation: none (application happens in the cash flow engine).
        Dependency: loan amortization schedules (loan tape not yet obtained).
        """
        raise not_implemented(
            "Loan.calculate_scheduled_principal", phase=2, dependency="Amortization schedule data"
        )

    def apply_prepayment(self, amount: Money) -> Money:
        """Reduce par by an unscheduled prepayment.

        Inputs: prepayment amount. Output: amount actually applied (capped at par).
        State mutation: decreases ``state.current_par``.
        Dependency: prepayment convention in docs/ASSUMPTIONS.md.
        """
        raise not_implemented("Loan.apply_prepayment", phase=2, dependency="Prepayment convention")

    def apply_default(self, default_date: date, amount: Money | None = None) -> Money:
        """Move (part of) the loan into default.

        Inputs: default date, optional partial amount. Output: par defaulted.
        State mutation: sets ``is_defaulted``/``default_date``, moves par to ``defaulted_par``.
        Dependency: indenture definition of "Defaulted Obligation".
        """
        raise not_implemented(
            "Loan.apply_default", phase=2, dependency='Definition of "Defaulted Obligation"'
        )

    def receive_recovery(self, amount: Money) -> Money:
        """Record recovery cash on a defaulted loan.

        Inputs: recovery amount. Output: cash received (classified as principal proceeds?).
        State mutation: reduces ``defaulted_par``.
        Dependency: classification of recoveries in "Principal Proceeds" definition.
        """
        raise not_implemented(
            "Loan.receive_recovery", phase=2, dependency="Treatment of recoveries in proceeds"
        )

    def project_period(
        self, start: date, end: date, scenario: ScenarioAssumptions, period: int
    ) -> dict[str, Money]:
        """One-period cash flows for this loan under a scenario.

        Output: mapping with interest, scheduled principal, prepayment, default and
        recovery amounts. State mutation: yes (combines the methods above).
        Dependency: all Phase 2 loan methods.
        """
        raise not_implemented("Loan.project_period", phase=2, dependency="Loan cash flow methods")


__all__ = ["Loan", "LoanState", "LoanTerms"]
