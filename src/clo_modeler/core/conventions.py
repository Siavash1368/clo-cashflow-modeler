"""Units, conventions and calendar arithmetic used throughout clo_modeler.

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

Currency is held as unrounded ``float`` (docs/ASSUMPTIONS.md A-001); a one-cent
absolute tolerance is used by the conservation checks (A-002).

This module also provides the calendar arithmetic used everywhere else:
day-count year fractions, month arithmetic, business-day adjustment and the
annual-to-periodic rate conversions (CPR -> SMM, CDR -> MDR).
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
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
MONEY_TOLERANCE: Final[float] = 0.01
"""Absolute currency tolerance (one cent) used by conservation checks."""


class DayCountConvention(StrEnum):
    """Day count conventions that may appear in the indenture.

    MFIC Bethesda CLO 2 floating-rate notes accrue on Actual/360 (Indenture
    Section 2.7(g)); fixed-rate notes (none issued) would use 30/360.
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


# --------------------------------------------------------------------- day count
def _is_last_day_of_february(d: date) -> bool:
    return d.month == 2 and d.day == calendar.monthrange(d.year, 2)[1]


def year_fraction(start: date, end: date, convention: DayCountConvention) -> float:
    """Accrual year fraction between ``start`` (inclusive) and ``end`` (exclusive).

    * ACT/360: actual days / 360 (money-market convention used by CLO notes).
    * ACT/365: actual days / 365 (fixed denominator).
    * 30/360: US (Bond Basis) — D1 = 31 -> 30; D2 = 31 and D1 >= 30 -> 30;
      end-of-February rule applied when the start date is the last day of February.
    * ACT/ACT: ISDA — days falling in each calendar year divided by that
      year's length.

    Returns 0.0 when ``end <= start``. Pure function.
    """
    if end <= start:
        return 0.0
    if convention is DayCountConvention.ACT_360:
        return (end - start).days / 360.0
    if convention is DayCountConvention.ACT_365:
        return (end - start).days / 365.0
    if convention is DayCountConvention.THIRTY_360:
        d1, d2 = start.day, end.day
        if _is_last_day_of_february(start):
            if _is_last_day_of_february(end):
                d2 = 30
            d1 = 30
        if d1 == 31:
            d1 = 30
        if d2 == 31 and d1 >= 30:
            d2 = 30
        days = 360 * (end.year - start.year) + 30 * (end.month - start.month) + (d2 - d1)
        return days / 360.0
    if convention is DayCountConvention.ACT_ACT:
        total = 0.0
        cursor = start
        while cursor < end:
            segment_end = min(date(cursor.year + 1, 1, 1), end)
            days_in_year = 366 if calendar.isleap(cursor.year) else 365
            total += (segment_end - cursor).days / days_in_year
            cursor = segment_end
        return total
    raise ValueError(f"unsupported day count convention: {convention!r}")


# ---------------------------------------------------------------------- calendar
def add_months(d: date, months: int, day: int | None = None) -> date:
    """Shift ``d`` by ``months`` calendar months, clamping to month end.

    ``day`` forces the target day of month (e.g. 23 for "the 23rd day of each
    January, April, July and October"); it is also clamped to month end.
    """
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    target_day = d.day if day is None else day
    return date(year, month, min(target_day, calendar.monthrange(year, month)[1]))


def is_business_day(d: date) -> bool:
    """Weekend-only business-day calendar (Saturday and Sunday are holidays).

    Public holidays (New York / U.S. Government Securities) are NOT modeled —
    docs/ASSUMPTIONS.md A-011. Payment dates can therefore differ by a day
    from the actual trustee schedule around holidays.
    """
    return d.weekday() < 5


def next_business_day(d: date) -> date:
    """``d`` if it is a business day, otherwise the next business day (Following)."""
    while not is_business_day(d):
        d += timedelta(days=1)
    return d


def subtract_business_days(d: date, n: int) -> date:
    """Date falling ``n`` business days before ``d`` (weekend-only calendar)."""
    if n < 0:
        raise ValueError("n must be non-negative")
    cursor = d
    remaining = n
    while remaining > 0:
        cursor -= timedelta(days=1)
        if is_business_day(cursor):
            remaining -= 1
    return cursor


# ------------------------------------------------------------- rate conversions
def annual_to_periodic_rate(annual_rate: Rate, period_years: float) -> Rate:
    """Convert an annualised rate (CPR, CDR) to a per-period probability.

    ``p = 1 - (1 - annual_rate) ** period_years``. With ``period_years = 1/12``
    this is the market-standard SMM = 1 - (1 - CPR)^(1/12) and
    MDR = 1 - (1 - CDR)^(1/12). It preserves the annual survival probability
    under compounding: ``(1 - p) ** (1 / period_years) == 1 - annual_rate``.
    For a quarterly collection period of ``d`` days the model uses
    ``period_years = d / 365`` (A-005).
    """
    if not 0.0 <= annual_rate <= 1.0:
        raise ValueError(f"annual rate must be in [0, 1], got {annual_rate}")
    if period_years < 0:
        raise ValueError("period_years must be non-negative")
    if period_years == 0:
        return 0.0
    if annual_rate == 1.0:
        return 1.0
    return 1.0 - (1.0 - annual_rate) ** period_years


def periodic_to_annual_rate(periodic_rate: Rate, period_years: float) -> Rate:
    """Inverse of :func:`annual_to_periodic_rate` (e.g. SMM -> CPR)."""
    if not 0.0 <= periodic_rate <= 1.0:
        raise ValueError(f"periodic rate must be in [0, 1], got {periodic_rate}")
    if period_years <= 0:
        raise ValueError("period_years must be positive")
    return 1.0 - (1.0 - periodic_rate) ** (1.0 / period_years)


__all__ = [
    "BPS_PER_UNIT",
    "DEFAULT_CURRENCY",
    "MONEY_TOLERANCE",
    "BasisPoints",
    "DayCountConvention",
    "Money",
    "Rate",
    "RateType",
    "Ratio",
    "add_months",
    "annual_to_periodic_rate",
    "bps_to_decimal",
    "decimal_to_bps",
    "decimal_to_percent",
    "is_business_day",
    "next_business_day",
    "percent_to_decimal",
    "periodic_to_annual_rate",
    "subtract_business_days",
    "year_fraction",
]
