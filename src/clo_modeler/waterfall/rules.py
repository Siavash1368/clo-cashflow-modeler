"""Payment rules: the data representation of one Priority of Payments clause.

A waterfall is an ordered tuple of :class:`PaymentRule` records transcribed
from the indenture (clause label, payee, condition, source section). The
interpreter in :mod:`clo_modeler.waterfall.priority` reads them in order; no
clause sequence is hard-coded in Python.

Supported categories and how the amount due is determined:

=======================  ============================================================
category                 amount due
=======================  ============================================================
taxes_and_fees           ``context.fee_due[payee]`` (taxes)
administrative_expenses  ``context.fee_due[payee]`` (``admin_capped`` / ``admin_excess``)
management_fee           ``context.fee_due[payee]`` (senior / subordinated / incentive)
note_interest            interest outstanding on tranche ``payee``
deferred_interest        Deferred Interest outstanding on tranche ``payee``
note_principal           principal of ``payee``; or, with ``params.sequence``, the
                         Note Payment Sequence (all available cash)
coverage_test_cure       pro-forma cure amount for ``params.group`` (Note Payment Sequence)
reinvestment             all available cash (to collateral purchases) if the manager
                         reinvests; otherwise skipped
reserve                  ``context.reserve_amount`` deposited to account ``payee``
residual                 all remaining cash to subordinated class ``payee``
other                    must be gated by a condition that is false in the model;
                         raises if triggered
=======================  ============================================================

Supported conditions: ``in_reinvestment_period``, ``after_reinvestment_period``,
``coverage_fail:<group>``, ``controlling_class:<tranche_id>``,
``redemption_date``, ``rating_confirmation_failure``, ``special_redemption``,
``incentive_hurdle_met``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from clo_modeler.core.conventions import Money

if TYPE_CHECKING:
    from clo_modeler.coverage.calculator import CoverageCalculator, CoverageInputs


class PaymentCategory(StrEnum):
    """Broad type of a waterfall step. Exact steps come from the indenture."""

    TAXES_AND_FEES = "taxes_and_fees"
    ADMINISTRATIVE_EXPENSES = "administrative_expenses"
    MANAGEMENT_FEE = "management_fee"
    NOTE_INTEREST = "note_interest"
    NOTE_PRINCIPAL = "note_principal"
    COVERAGE_TEST_CURE = "coverage_test_cure"
    DEFERRED_INTEREST = "deferred_interest"
    RESERVE = "reserve"
    REINVESTMENT = "reinvestment"
    RESIDUAL = "residual"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class PaymentRule:
    """One clause of a Priority of Payments (immutable).

    Attributes:
        step_id: Clause label exactly as in the indenture (e.g. ``"(A)"``, ``"(B)(i)"``).
        description: Short paraphrase of the clause.
        category: Broad category.
        payee: Tranche id, fee recipient or account name.
        cap: Fixed cap amount if the clause is capped (``None`` = uncapped).
        condition: Name of a condition gating the step (see module docstring).
        pro_rata_group: Consecutive steps in the same group are paid pro rata.
        source_section: Indenture section reference — required for
            transaction-specific execution.
        params: Extra clause-specific parameters (read-only).
    """

    step_id: str
    description: str
    category: PaymentCategory
    payee: str | None = None
    cap: Money | None = None
    condition: str | None = None
    pro_rata_group: str | None = None
    source_section: str | None = None
    params: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.step_id.strip():
            raise ValueError("step_id must be non-empty")
        object.__setattr__(self, "category", PaymentCategory(self.category))
        object.__setattr__(self, "params", MappingProxyType(dict(self.params)))
        if self.cap is not None and self.cap < 0:
            raise ValueError("cap must be non-negative")


@dataclass(slots=True)
class WaterfallContext:
    """Period information a waterfall needs beyond cash and state.

    Attributes:
        period / payment_date: Payment period and date.
        in_reinvestment_period: Whether the Reinvestment Period is in effect.
        is_redemption_date: Whether the Payment Date is a Redemption Date.
        rating_confirmation_failure: S&P initial-rating confirmation outstanding.
        fee_due: Fee / expense name -> amount due (shared across the interest
            and principal waterfalls of the same Payment Date and reduced as paid).
        reserve_amount: Interest Proceeds to deposit in the reserve account.
        manager_reinvests: Whether discretionary reinvestment is exercised.
        note_payment_sequence: ``(action, tranche_id)`` pairs.
        coverage: Coverage calculator for cure amounts (``None`` = no tests).
        coverage_inputs: Determination-date coverage inputs.
        failing_groups: Coverage groups failing on the Determination Date.
        incentive_hurdle_met: Callable returning whether an incentive-fee hurdle
            is met given the cash proposed for the residual.
    """

    period: int
    payment_date: date | None = None
    in_reinvestment_period: bool = False
    is_redemption_date: bool = False
    rating_confirmation_failure: bool = False
    fee_due: dict[str, Money] = field(default_factory=dict)
    reserve_amount: Money = 0.0
    manager_reinvests: bool = True
    note_payment_sequence: tuple[tuple[str, str], ...] = ()
    coverage: CoverageCalculator | None = None
    coverage_inputs: CoverageInputs | None = None
    failing_groups: set[str] = field(default_factory=set)
    incentive_hurdle_met: Callable[[Money], bool] | None = None


@dataclass(slots=True)
class WaterfallResult:
    """Outcome of executing a waterfall once.

    Attributes:
        payments: Amount paid per ``step_id`` in execution order.
        unpaid: Amount due but unpaid per ``step_id``.
        remaining_cash: Cash left after the final step (zero unless retained).
        trace: Step-by-step audit records.
        interest_paid / deferred_interest_paid / principal_paid: By tranche.
        fees_paid: By payee.
        residual_paid: Cash to subordinated classes.
        reinvestment_cash: Cash released for collateral purchases.
        reserve_deposits: Cash deposited to reserve accounts.
        cure_paid: Cash applied to coverage-test cures, by group.
    """

    payments: dict[str, Money] = field(default_factory=dict)
    unpaid: dict[str, Money] = field(default_factory=dict)
    remaining_cash: Money = 0.0
    trace: list[dict[str, Any]] = field(default_factory=list)
    interest_paid: dict[str, Money] = field(default_factory=dict)
    deferred_interest_paid: dict[str, Money] = field(default_factory=dict)
    principal_paid: dict[str, Money] = field(default_factory=dict)
    fees_paid: dict[str, Money] = field(default_factory=dict)
    residual_paid: Money = 0.0
    reinvestment_cash: Money = 0.0
    reserve_deposits: Money = 0.0
    cure_paid: dict[str, Money] = field(default_factory=dict)

    def total_paid(self) -> Money:
        """Total cash applied by the waterfall (excluding ``remaining_cash``)."""
        return float(sum(self.payments.values()))


__all__ = ["PaymentCategory", "PaymentRule", "WaterfallContext", "WaterfallResult"]
