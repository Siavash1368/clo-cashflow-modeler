"""Scenario assumptions — inputs that are neither contractual nor state.

Prepayment, default, recovery, pricing, expense and reference-rate assumptions
are choices made by the analyst. They are kept separate from :class:`DealTerms`
(what the documents say) and :class:`TransactionState` (what has happened).
Every scenario is an *analytical assumption*, not historical data and not an
official rating-agency stress.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from clo_modeler.core.conventions import Rate
from clo_modeler.exceptions import MissingAssumptionError

DEFAULT_MODES = ("deterministic", "stochastic")


@dataclass(frozen=True, slots=True)
class ScenarioAssumptions:
    """Analyst assumptions for one projection scenario (immutable).

    All rates are annualised decimal fractions. Vectors, when supplied, are
    indexed by payment period (element 0 applies to period 1) and override the
    flat value for the periods they cover; the last element is carried forward.

    Attributes:
        name: Scenario label (e.g. ``"base"``).
        cpr: Annual constant prepayment rate.
        cdr: Annual constant default rate.
        recovery_rate: Fraction of defaulted par recovered in cash.
        recovery_lag_months: Months between default and recovery receipt.
        reference_rate_curve: Projected 3M Term SOFR fixing per payment period.
        reinvestment_price: Purchase price of reinvested assets (fraction of par).
        reinvestment_spread_bps: Spread of reinvested assets (bps).
        reinvestment_term_years: Maturity of reinvested assets from purchase date.
        reinvestment_floor: SOFR floor on reinvested assets (decimal).
        reinvestment_rating: S&P-style rating assigned to reinvested assets.
        reinvestment_recovery_rate: Agency recovery-rate input for new assets.
        cpr_vector / cdr_vector: Optional period-by-period overrides.
        default_mode: ``"deterministic"`` (expected-value fractional defaults on
            every loan) or ``"stochastic"`` (whole-loan Bernoulli defaults).
        seed: Random seed (stochastic defaults and rating-migration selection).
        ccc_migration_rate: Annual probability that a performing non-CCC loan is
            downgraded to CCC (seeded selection; affects CCC Excess only).
        performing_price / ccc_price / defaulted_price: Market prices (fraction
            of par) used for Market Value based adjustments and liquidations.
        admin_expenses_annual: Assumed actual Administrative Expenses per annum.
        taxes_per_period: Assumed taxes and governmental fees per payment date.
        optional_redemption_date: Earliest date an Optional Redemption is
            assumed to be directed (``None`` = no call).
        liquidation_price: Price for collateral sold at redemption / maturity.
        accelerate_on_eod: Whether the Controlling Class is assumed to
            accelerate when an Event of Default occurs (Indenture §5.2(a)).
        reinvestment_period_end_override: Earlier Reinvestment Period end
            (models the manager's clause (iii) election in the definition).
        manager_reinvests: Whether the manager reinvests Principal Proceeds
            during the Reinvestment Period (principal clause (L) is discretionary).
        rating_confirmation_failure: Whether S&P initial-rating confirmation is
            assumed to be outstanding (interest clause (N)); default ``False``.
        supplemental_reserve_per_period: Interest Proceeds the manager directs
            to the Supplemental Reserve Account (interest clause (Q)).
        description: Free text.
        tags: Labels.

    The annual-to-periodic conversion is
    :func:`clo_modeler.core.conventions.annual_to_periodic_rate` (A-005).
    """

    name: str
    cpr: Rate | None = None
    cdr: Rate | None = None
    recovery_rate: Rate | None = None
    recovery_lag_months: int | None = None
    reference_rate_curve: tuple[Rate, ...] = ()
    reinvestment_price: float | None = None
    reinvestment_spread_bps: float | None = None
    reinvestment_term_years: float | None = None
    reinvestment_floor: Rate = 0.0
    reinvestment_rating: str = "B"
    reinvestment_recovery_rate: Rate = 0.45
    cpr_vector: tuple[Rate, ...] = ()
    cdr_vector: tuple[Rate, ...] = ()
    default_mode: str = "deterministic"
    seed: int = 20250224
    ccc_migration_rate: Rate = 0.0
    performing_price: float = 1.0
    ccc_price: float = 0.75
    defaulted_price: float = 0.40
    admin_expenses_annual: float = 0.0
    taxes_per_period: float = 0.0
    optional_redemption_date: date | None = None
    liquidation_price: float = 1.0
    accelerate_on_eod: bool = True
    reinvestment_period_end_override: date | None = None
    manager_reinvests: bool = True
    rating_confirmation_failure: bool = False
    supplemental_reserve_per_period: float = 0.0
    description: str = ""
    tags: Sequence[str] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        """Structural range checks (no financial judgement)."""
        if not self.name.strip():
            raise ValueError("scenario name must be non-empty")
        for label in ("cpr", "cdr", "recovery_rate", "ccc_migration_rate"):
            value = getattr(self, label)
            if value is not None and not 0.0 <= value <= 1.0:
                raise ValueError(f"{label} must be a decimal fraction in [0, 1], got {value}")
        for label in ("cpr_vector", "cdr_vector"):
            for value in getattr(self, label):
                if not 0.0 <= value <= 1.0:
                    raise ValueError(f"{label} entries must be in [0, 1], got {value}")
        if self.recovery_lag_months is not None and self.recovery_lag_months < 0:
            raise ValueError("recovery_lag_months must be non-negative")
        if self.default_mode not in DEFAULT_MODES:
            raise ValueError(f"default_mode must be one of {DEFAULT_MODES}")
        for label in ("performing_price", "ccc_price", "defaulted_price", "liquidation_price"):
            if not 0.0 <= getattr(self, label) <= 2.0:
                raise ValueError(f"{label} must be a price as a fraction of par")
        for rate in self.reference_rate_curve:
            if not -0.05 <= rate <= 0.5:
                raise ValueError(f"reference rate {rate} looks like a percentage, not a decimal")
        object.__setattr__(self, "reference_rate_curve", tuple(self.reference_rate_curve))
        object.__setattr__(self, "cpr_vector", tuple(self.cpr_vector))
        object.__setattr__(self, "cdr_vector", tuple(self.cdr_vector))
        object.__setattr__(self, "tags", tuple(self.tags))

    # ------------------------------------------------------------ accessors
    def _require(self, label: str) -> Any:
        value = getattr(self, label)
        if value is None:
            raise MissingAssumptionError(
                f"Scenario '{self.name}': assumption '{label}' is not set; "
                "choose and document it (docs/ASSUMPTIONS.md) before running."
            )
        return value

    @staticmethod
    def _vector_value(vector: tuple[Rate, ...], period: int) -> Rate | None:
        if not vector:
            return None
        return vector[min(max(period, 1), len(vector)) - 1]

    def cpr_for(self, period: int) -> Rate:
        """Annual CPR applying to ``period`` (vector override, else flat)."""
        value = self._vector_value(self.cpr_vector, period)
        return value if value is not None else float(self._require("cpr"))

    def cdr_for(self, period: int) -> Rate:
        """Annual CDR applying to ``period`` (vector override, else flat)."""
        value = self._vector_value(self.cdr_vector, period)
        return value if value is not None else float(self._require("cdr"))

    def reference_rate(self, period: int) -> Rate:
        """Projected Benchmark fixing for ``period`` (last value carried forward)."""
        value = self._vector_value(self.reference_rate_curve, period)
        if value is None:
            raise MissingAssumptionError(f"Scenario '{self.name}': reference_rate_curve is empty.")
        return value

    def require_recovery(self) -> tuple[Rate, int]:
        """``(recovery_rate, recovery_lag_months)``, raising if either is unset."""
        return float(self._require("recovery_rate")), int(self._require("recovery_lag_months"))

    def with_overrides(self, **changes: Any) -> ScenarioAssumptions:
        """Return a new scenario with selected fields replaced (scenario isolation)."""
        return dataclasses.replace(self, **changes)


__all__ = ["DEFAULT_MODES", "ScenarioAssumptions"]
