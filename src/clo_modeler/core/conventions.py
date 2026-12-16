"""Units and conventions used throughout clo_modeler.

These conventions are fixed project-wide so that no function has to guess the
unit of a number it receives. See docs/ARCHITECTURE.md §Conventions.

=================  ===========================  ===============================
Quantity           Representation               Example
=================  ===========================  ===============================
Currency amount    ``float`` USD (``Money``)    ``250_000_000.0``
Rate / coupon      decimal fraction (``Rate``)  ``0.0525`` means 5.25 %
Spread / margin    basis points (``BasisPoints``) ``150.0`` means 1.50 %
Ratio / test value decimal fraction (``Ratio``) ``1.2534`` means 125.34 %
Date               ``datetime.date``            ``date(2025, 2, 24)``
Period index       ``int``, first payment = 1   ``period = 1``
=================  ===========================  ===============================

Percentages written as ``5.25`` are never stored internally; convert at the
input/output boundary with :func:`percent_to_decimal`.

The choice of ``float`` (rather than ``decimal.Decimal``) for currency is
provisional; it is revisited in roadmap Phase 3 once reconciliation tolerances
against trustee reports are known. See docs/ASSUMPTIONS.md (A-001).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final, TypeAlias

Money: TypeAlias = float
"""Currency amount in the deal currency (USD), unrounded."""

Rate: TypeAlias = float
"""Annualised rate expressed as a decimal fraction (0.05 == 5 %)."""

BasisPoints: TypeAlias = float
"""Spread or margin in basis points (100 bp == 1 %)."""

Ratio: TypeAlias = float
"""Dimensionless ratio as a decimal fraction (1.25 == 125 %)."""

DEFAULT_CURRENCY: Final[str] = "USD"
BPS_PER_UNIT: Final[float] = 10_000.0


class DayCountConvention(StrEnum):
    """Day count conventions that may appear in the indenture.

    The convention applicable to each note class and asset is a contractual
    term (TBD until verified). Year-fraction arithmetic is implemented in Phase 2.
    """

    ACT_360 = "ACT/360"
    ACT_365 = "ACT/365"
    THIRTY_360 = "30/360"
    ACT_ACT = "ACT/ACT"


class RateType(StrEnum):
    """Whether an instrument pays a fixed or floating coupon."""

    FIXED = "fixed"
    FLOATING = "floating"


def bps_to_decimal(bps: BasisPoints) -> Rate:
    """Convert basis points to a decimal rate (150 -> 0.015). Pure unit conversion."""
    return bps / BPS_PER_UNIT


def decimal_to_bps(rate: Rate) -> BasisPoints:
    """Convert a decimal rate to basis points (0.015 -> 150). Pure unit conversion."""
    return rate * BPS_PER_UNIT


def percent_to_decimal(percent: float) -> Rate:
    """Convert a percentage figure to a decimal fraction (5.25 -> 0.0525)."""
    return percent / 100.0


def decimal_to_percent(rate: Rate) -> float:
    """Convert a decimal fraction to a percentage figure (0.0525 -> 5.25)."""
    return rate * 100.0


__all__ = [
    "BPS_PER_UNIT",
    "DEFAULT_CURRENCY",
    "BasisPoints",
    "DayCountConvention",
    "Money",
    "Rate",
    "RateType",
    "Ratio",
    "bps_to_decimal",
    "decimal_to_bps",
    "decimal_to_percent",
    "percent_to_decimal",
]
