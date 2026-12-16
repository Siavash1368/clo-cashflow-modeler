"""Scenario assumptions — inputs that are neither contractual nor state.

Prepayment, default, recovery and reference-rate assumptions are choices made
by the analyst. They are kept separate from :class:`DealTerms` (what the
documents say) and :class:`TransactionState` (what has happened).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from clo_modeler.core.conventions import Rate


@dataclass(frozen=True, slots=True)
class ScenarioAssumptions:
    """Analyst assumptions for one projection scenario (immutable).

    All rates are annualised decimal fractions. Vectors, when supplied, are
    indexed by payment period (element 0 applies to period 1) and override the
    flat value for the periods they cover.

    Attributes:
        name: Scenario label (e.g. ``"baseline"``).
        cpr: Annual constant prepayment rate.
        cdr: Annual constant default rate.
        recovery_rate: Fraction of defaulted par recovered.
        recovery_lag_months: Months between default and recovery receipt.
        reference_rate_curve: Projected reference rate (e.g. 3M Term SOFR) per period.
        reinvestment_price: Purchase price of reinvested assets as fraction of par.
        reinvestment_spread_bps: Spread of reinvested assets in basis points.
        cpr_vector / cdr_vector: Optional period-by-period overrides.
        description: Free text.

    How the flat annual rates are converted to period rates is a modeling
    decision implemented in Phase 2 (docs/ASSUMPTIONS.md).
    """

    name: str
    cpr: Rate | None = None
    cdr: Rate | None = None
    recovery_rate: Rate | None = None
    recovery_lag_months: int | None = None
    reference_rate_curve: tuple[Rate, ...] = ()
    reinvestment_price: float | None = None
    reinvestment_spread_bps: float | None = None
    cpr_vector: tuple[Rate, ...] = ()
    cdr_vector: tuple[Rate, ...] = ()
    description: str = ""
    tags: Sequence[str] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        """Structural range checks (no financial judgement)."""
        if not self.name.strip():
            raise ValueError("scenario name must be non-empty")
        for label in ("cpr", "cdr", "recovery_rate"):
            value = getattr(self, label)
            if value is not None and not 0.0 <= value <= 1.0:
                raise ValueError(f"{label} must be a decimal fraction in [0, 1], got {value}")
        for label in ("cpr_vector", "cdr_vector"):
            for value in getattr(self, label):
                if not 0.0 <= value <= 1.0:
                    raise ValueError(f"{label} entries must be in [0, 1], got {value}")
        if self.recovery_lag_months is not None and self.recovery_lag_months < 0:
            raise ValueError("recovery_lag_months must be non-negative")


__all__ = ["ScenarioAssumptions"]
