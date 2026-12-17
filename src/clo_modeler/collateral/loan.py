"""Collateral loans: immutable terms, mutable state, and the composed ``Loan``.

A ``Loan`` is ``LoanTerms`` (what the credit agreement says) plus ``LoanState``
(what has happened to it). Behaviour lives on ``Loan``; neither part inherits
from the other.

Within-period event ordering (competing-risk convention, docs/ASSUMPTIONS.md
A-012), applied by :meth:`Loan.project_period` to one Collection Period:

1. **Default** — the periodic default probability (MDR-type conversion of the
   annual CDR) is applied to the *beginning* performing par. Defaulted par is
   dated at the start of the period, stops accruing interest and moves to the
   defaulted bucket with a scheduled recovery.
2. **Recovery** — recoveries whose receipt date falls in the period are
   received in cash; the unrecovered remainder of that defaulted par is
   written off as a realized loss at the same time.
3. **Interest** — accrues on the surviving performing par for the period.
4. **Scheduled principal** — amortization instalments and the bullet at
   maturity are paid from the surviving par.
5. **Prepayment** — the periodic prepayment rate is applied to the par
   remaining after scheduled principal.

Because defaults are removed before prepayments are computed and prepayments
apply only to surviving par, no par is counted twice.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np

from clo_modeler.core.conventions import (
    BasisPoints,
    DayCountConvention,
    Money,
    Rate,
    RateType,
    add_months,
    annual_to_periodic_rate,
    bps_to_decimal,
    year_fraction,
)
from clo_modeler.core.provenance import VerificationStatus
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.exceptions import UnverifiedTermError

CCC_RATINGS = frozenset({"CCC+", "CCC", "CCC-"})
"""S&P-style ratings treated as CCC Collateral Obligations (CCC+ or lower,
above the CC / SD levels that make an obligation a Defaulted Obligation)."""

DEFAULT_RATINGS = frozenset({"CC", "C", "SD", "D"})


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
        industry: Industry classification (S&P Industry Classification style).
        rating_moodys / rating_sp / rating_fitch: Ratings used by quality tests.
        is_senior_secured: Senior secured (first lien) status.
        lien: ``"first_lien"``, ``"first_lien_last_out"``, ``"second_lien"`` or
            ``"unsecured"`` (concentration limitations).
        is_cov_lite: Cov-Lite Loan flag (concentration limitation).
        country: Obligor domicile (ISO code).
        purchase_price: Acquisition price as a fraction of par (Discount Obligations).
        acquisition_date: Date the Issuer acquired the obligation.
        agency_recovery_rate: Recovery-rate input used for the S&P/Fitch
            Collateral Value of a Defaulted Obligation (agency tables are not
            reproduced; this is an explicit input).
        amortization: Scheduled amortization as ``(date, amount)`` pairs, in
            original-par terms.
        data_status: Provenance of the loan record (SYNTHETIC for the demo pool).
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
    rating_fitch: str | None = None
    is_senior_secured: bool | None = None
    lien: str | None = None
    is_cov_lite: bool | None = None
    country: str | None = None
    purchase_price: float = 1.0
    acquisition_date: date | None = None
    agency_recovery_rate: Rate | None = None
    amortization: tuple[tuple[date, Money], ...] = ()
    data_status: VerificationStatus = VerificationStatus.SYNTHETIC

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
        if not 0.0 < self.purchase_price <= 2.0:
            raise ValueError("purchase_price must be a fraction of par")
        if self.agency_recovery_rate is not None and not 0 <= self.agency_recovery_rate <= 1:
            raise ValueError("agency_recovery_rate must be in [0, 1]")
        object.__setattr__(
            self,
            "amortization",
            tuple(sorted((d, float(a)) for d, a in self.amortization)),
        )
        if sum(a for _, a in self.amortization) > self.original_par + 1e-6:
            raise ValueError("scheduled amortization exceeds original par")


@dataclass(slots=True)
class PendingRecovery:
    """Defaulted par awaiting resolution.

    Attributes:
        default_date: Date of default (start of the default period).
        receipt_date: Date the recovery cash is assumed received.
        defaulted_par: Par that defaulted.
        recovery_cash: Cash expected at ``receipt_date``.
    """

    default_date: date
    receipt_date: date
    defaulted_par: Money
    recovery_cash: Money


@dataclass(slots=True)
class LoanState:
    """Mutable state of one collateral obligation.

    Attributes:
        current_par: Outstanding *performing* principal balance.
        accrued_interest: Interest accrued but not yet received (the projection
            collects interest within the Collection Period, so this stays 0
            unless loaded from a snapshot).
        is_defaulted: ``True`` once the whole loan has defaulted.
        default_date: Date of the (first) default, if any.
        defaulted_par: Par outstanding in default awaiting recovery.
        market_price: Latest price as a fraction of par.
        current_rating_moodys / current_rating_sp / current_rating_fitch:
            Ratings as of the state date (``None`` = original rating).
        pending_recoveries: Scheduled recoveries on defaulted par.
        cumulative_*: Lifetime totals used by the par roll-forward checks.
    """

    current_par: Money
    accrued_interest: Money = 0.0
    is_defaulted: bool = False
    default_date: date | None = None
    defaulted_par: Money = 0.0
    market_price: float | None = None
    current_rating_moodys: str | None = None
    current_rating_sp: str | None = None
    current_rating_fitch: str | None = None
    pending_recoveries: list[PendingRecovery] = field(default_factory=list)
    cumulative_defaults: Money = 0.0
    cumulative_recoveries: Money = 0.0
    cumulative_realized_loss: Money = 0.0
    cumulative_scheduled_principal: Money = 0.0
    cumulative_prepayments: Money = 0.0

    def __post_init__(self) -> None:
        if self.current_par < 0:
            raise ValueError("current_par must be non-negative")
        if self.defaulted_par < 0:
            raise ValueError("defaulted_par must be non-negative")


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

    def copy(self) -> Loan:
        """Independent copy (terms shared, state and pending recoveries copied)."""
        s = self.state
        new_state = LoanState(
            current_par=s.current_par,
            accrued_interest=s.accrued_interest,
            is_defaulted=s.is_defaulted,
            default_date=s.default_date,
            defaulted_par=s.defaulted_par,
            market_price=s.market_price,
            current_rating_moodys=s.current_rating_moodys,
            current_rating_sp=s.current_rating_sp,
            current_rating_fitch=s.current_rating_fitch,
            pending_recoveries=[
                PendingRecovery(p.default_date, p.receipt_date, p.defaulted_par, p.recovery_cash)
                for p in s.pending_recoveries
            ],
            cumulative_defaults=s.cumulative_defaults,
            cumulative_recoveries=s.cumulative_recoveries,
            cumulative_realized_loss=s.cumulative_realized_loss,
            cumulative_scheduled_principal=s.cumulative_scheduled_principal,
            cumulative_prepayments=s.cumulative_prepayments,
        )
        return Loan(self.terms, new_state)

    # ---------------------------------------------------------- classification
    @property
    def rating_sp(self) -> str | None:
        """Current S&P-style rating (state override, else original)."""
        return self.state.current_rating_sp or self.terms.rating_sp

    @property
    def rating_fitch(self) -> str | None:
        """Current Fitch-style rating (state override, else original)."""
        return self.state.current_rating_fitch or self.terms.rating_fitch

    def is_ccc(self) -> bool:
        """CCC Collateral Obligation under S&P *or* Fitch rating (CCC+ or lower)."""
        return (self.rating_sp in CCC_RATINGS) or (self.rating_fitch in CCC_RATINGS)

    def is_performing(self) -> bool:
        """Has performing par outstanding."""
        return self.state.current_par > 0.0

    def is_discount_obligation(
        self, high_rating_threshold: float, low_rating_threshold: float
    ) -> bool:
        """Discount Obligation test on the purchase price (Indenture §1.1).

        Threshold depends on whether the S&P rating is "B-" or higher. The
        cure proviso (30 consecutive days with Market Value >= 90%) and the
        swap-purchase exception are not modeled (A-016).
        """
        low = self.rating_sp is not None and _sp_rank(self.rating_sp) > _sp_rank("B-")
        threshold = low_rating_threshold if low else high_rating_threshold
        return self.terms.purchase_price < threshold

    # -------------------------------------------------------------- financial
    def coupon_rate(self, reference_rate: Rate) -> Rate:
        """All-in annual coupon for the accrual period.

        Floating: ``max(reference_rate, floor) + spread``; without a floor the
        reference rate is used as is. Fixed: the fixed coupon.

        Raises :class:`UnverifiedTermError` if the spread / coupon is missing.
        State mutation: none.
        """
        t = self.terms
        if t.rate_type is RateType.FIXED:
            if t.fixed_coupon is None:
                raise UnverifiedTermError(f"loan {t.loan_id}: fixed_coupon missing")
            return t.fixed_coupon
        if t.spread_bps is None:
            raise UnverifiedTermError(f"loan {t.loan_id}: spread_bps missing")
        base = (
            reference_rate
            if t.reference_rate_floor is None
            else max(reference_rate, t.reference_rate_floor)
        )
        return base + bps_to_decimal(t.spread_bps)

    def accrue_interest(self, start: date, end: date, reference_rate: Rate) -> Money:
        """Interest earned on current performing par over ``[start, end)``.

        ``interest = current_par x coupon x year_fraction(start, end, day_count)``.
        Defaulted par earns nothing. Pure (no state mutation): the projection
        treats accrued interest as collected within the Collection Period.
        """
        if self.state.current_par <= 0.0:
            return 0.0
        if self.terms.day_count is None:
            raise UnverifiedTermError(f"loan {self.loan_id}: day_count missing")
        yf = year_fraction(start, end, self.terms.day_count)
        return self.state.current_par * self.coupon_rate(reference_rate) * yf

    def calculate_scheduled_principal(self, start: date, end: date) -> Money:
        """Scheduled amortization and maturity principal due in ``[start, end)``.

        Instalments are stated in original-par terms and scaled by the ratio of
        current performing par to the scheduled balance outstanding before the
        instalment (so prepayments and partial defaults reduce later
        instalments pro rata). If the maturity date falls in the window the
        whole remaining par is due. Result is capped at current par.
        State mutation: none.
        """
        par = self.state.current_par
        if par <= 0.0:
            return 0.0
        if start <= self.terms.maturity_date < end or self.terms.maturity_date < start:
            return par
        due = 0.0
        scheduled_balance = self.terms.original_par
        for d, amount in self.terms.amortization:
            if d < start:
                scheduled_balance -= amount
                continue
            if d >= end:
                break
            if scheduled_balance > 0:
                due += amount * (par / scheduled_balance)
            scheduled_balance -= amount
        return min(due, par)

    def apply_scheduled_principal(self, amount: Money) -> Money:
        """Reduce performing par by a scheduled payment; return amount applied."""
        applied = min(max(amount, 0.0), self.state.current_par)
        self.state.current_par -= applied
        self.state.cumulative_scheduled_principal += applied
        return applied

    def apply_prepayment(self, amount: Money) -> Money:
        """Reduce par by an unscheduled prepayment.

        Inputs: prepayment amount. Output: amount actually applied (capped at par).
        State mutation: decreases ``state.current_par``.
        """
        if amount < 0:
            raise ValueError("prepayment amount must be non-negative")
        applied = min(amount, self.state.current_par)
        self.state.current_par -= applied
        self.state.cumulative_prepayments += applied
        return applied

    def apply_default(
        self,
        default_date: date,
        amount: Money | None = None,
        *,
        recovery_rate: Rate | None = None,
        recovery_lag_months: int | None = None,
    ) -> Money:
        """Move (part of) the loan into default.

        Inputs: default date, optional partial amount (``None`` = whole par),
        recovery rate and lag used to schedule the recovery cash.
        Output: par defaulted.
        State mutation: reduces ``current_par``, increases ``defaulted_par``,
        sets ``default_date`` (first default) and ``is_defaulted`` when no
        performing par remains; schedules a :class:`PendingRecovery`.
        """
        par = self.state.current_par
        defaulted = par if amount is None else min(max(amount, 0.0), par)
        if defaulted <= 0.0:
            return 0.0
        self.state.current_par -= defaulted
        self.state.defaulted_par += defaulted
        self.state.cumulative_defaults += defaulted
        if self.state.default_date is None:
            self.state.default_date = default_date
        if self.state.current_par <= 1e-9:
            self.state.current_par = 0.0
            self.state.is_defaulted = True
        if recovery_rate is not None:
            lag = recovery_lag_months or 0
            self.state.pending_recoveries.append(
                PendingRecovery(
                    default_date=default_date,
                    receipt_date=add_months(default_date, lag),
                    defaulted_par=defaulted,
                    recovery_cash=defaulted * recovery_rate,
                )
            )
        return defaulted

    def receive_recovery(self, amount: Money, resolved_par: Money | None = None) -> Money:
        """Record recovery cash on defaulted par and write off the remainder.

        Inputs: recovery cash and the defaulted par it resolves (``None`` =
        resolve ``amount`` of par, i.e. a 100% recovery on that slice).
        Output: realized loss (resolved par - cash, floored at 0).
        State mutation: reduces ``defaulted_par``; updates cumulative totals.
        Recoveries are Principal Proceeds (Indenture §1.1 "Interest Proceeds",
        proviso on Defaulted Obligations).
        """
        if amount < 0:
            raise ValueError("recovery amount must be non-negative")
        par = amount if resolved_par is None else resolved_par
        par = min(par, self.state.defaulted_par)
        loss = max(par - amount, 0.0)
        self.state.defaulted_par -= par
        if self.state.defaulted_par < 1e-9:
            self.state.defaulted_par = 0.0
        self.state.cumulative_recoveries += amount
        self.state.cumulative_realized_loss += loss
        return loss

    def process_recoveries(self, end: date) -> tuple[Money, Money]:
        """Receive every pending recovery dated before ``end``.

        Output: ``(recovery_cash, realized_loss)``. State mutation: yes.
        """
        cash = loss = 0.0
        remaining: list[PendingRecovery] = []
        for pending in self.state.pending_recoveries:
            if pending.receipt_date < end:
                loss += self.receive_recovery(pending.recovery_cash, pending.defaulted_par)
                cash += pending.recovery_cash
            else:
                remaining.append(pending)
        self.state.pending_recoveries = remaining
        return cash, loss

    def liquidate(self, price: float, defaulted_price: float) -> Money:
        """Sell all performing and defaulted par (redemption / maturity).

        Performing par sells at ``price``; defaulted par awaiting recovery sells
        at ``defaulted_price``. Returns sale proceeds; par differences are
        recorded as realized losses (or gains, negative loss). State mutation: yes.
        """
        performing = self.state.current_par
        defaulted = self.state.defaulted_par
        proceeds = performing * price + defaulted * defaulted_price
        self.state.cumulative_realized_loss += performing * (1 - price) + defaulted * (
            1 - defaulted_price
        )
        self.state.cumulative_recoveries += defaulted * defaulted_price
        self.state.current_par = 0.0
        self.state.defaulted_par = 0.0
        self.state.pending_recoveries = []
        return proceeds

    def project_period(
        self,
        start: date,
        end: date,
        scenario: ScenarioAssumptions,
        period: int,
        *,
        reference_rate: Rate | None = None,
        rng: np.random.Generator | None = None,
    ) -> dict[str, Money]:
        """One-period cash flows for this loan under a scenario.

        Applies the event ordering documented in the module docstring.
        ``period_years`` for the CPR/CDR conversion is ``days / 365``.
        In ``stochastic`` mode the whole loan defaults with the periodic
        probability using ``rng`` (required).

        Output keys: ``interest``, ``scheduled_principal``, ``prepayment``,
        ``default``, ``recovery``, ``realized_loss``, ``beginning_par``,
        ``ending_par``. State mutation: yes.
        """
        ref = scenario.reference_rate(period) if reference_rate is None else reference_rate
        period_years = (end - start).days / 365.0
        beginning = self.state.current_par
        out = dict.fromkeys(
            (
                "interest",
                "scheduled_principal",
                "prepayment",
                "default",
                "recovery",
                "realized_loss",
            ),
            0.0,
        )
        out["beginning_par"] = beginning

        # 1. defaults on beginning performing par
        if beginning > 0.0:
            mdr = annual_to_periodic_rate(scenario.cdr_for(period), period_years)
            recovery_rate, lag = scenario.require_recovery()
            if scenario.default_mode == "stochastic":
                if rng is None:
                    raise ValueError("stochastic default mode requires an rng")
                default_amount = beginning if rng.random() < mdr else 0.0
            else:
                default_amount = beginning * mdr
            if default_amount > 0.0:
                out["default"] = self.apply_default(
                    start, default_amount, recovery_rate=recovery_rate, recovery_lag_months=lag
                )

        # 2. recoveries due in the period (including zero-lag recoveries)
        out["recovery"], out["realized_loss"] = self.process_recoveries(end)

        # 3. interest on surviving performing par
        out["interest"] = self.accrue_interest(start, end, ref)

        # 4. scheduled amortization / bullet
        sched = self.calculate_scheduled_principal(start, end)
        out["scheduled_principal"] = self.apply_scheduled_principal(sched)

        # 5. prepayment of the remaining par
        if self.state.current_par > 0.0:
            smm = annual_to_periodic_rate(scenario.cpr_for(period), period_years)
            out["prepayment"] = self.apply_prepayment(self.state.current_par * smm)

        out["ending_par"] = self.state.current_par
        return out


_SP_SCALE = (
    "AAA",
    "AA+",
    "AA",
    "AA-",
    "A+",
    "A",
    "A-",
    "BBB+",
    "BBB",
    "BBB-",
    "BB+",
    "BB",
    "BB-",
    "B+",
    "B",
    "B-",
    "CCC+",
    "CCC",
    "CCC-",
    "CC",
    "C",
    "SD",
    "D",
)


def _sp_rank(rating: str) -> int:
    """Position on the S&P-style scale (0 = AAA); unknown ratings rank as CCC-."""
    try:
        return _SP_SCALE.index(rating)
    except ValueError:
        return _SP_SCALE.index("CCC-")


__all__ = ["CCC_RATINGS", "DEFAULT_RATINGS", "Loan", "LoanState", "LoanTerms", "PendingRecovery"]
