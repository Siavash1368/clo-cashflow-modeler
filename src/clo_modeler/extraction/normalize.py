"""Normalisation of extracted text into typed financial values."""

from __future__ import annotations

import re
from datetime import date, datetime

from clo_modeler.exceptions import DataExtractionError

MONTHS = {
    name: i
    for i, name in enumerate(
        [
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ],
        start=1,
    )
}


def parse_money(text: str) -> float:
    """``"U.S.$304,500,000"`` / ``"$304.5 million"`` -> 304500000.0."""
    cleaned = text.replace("U.S.", "").replace("US", "").strip()
    match = re.search(r"\$?\s*([\d,]+(?:\.\d+)?)\s*(million|billion)?", cleaned, re.IGNORECASE)
    if not match:
        raise DataExtractionError(f"not a money amount: {text!r}")
    value = float(match.group(1).replace(",", ""))
    scale = (match.group(2) or "").lower()
    if scale == "million":
        value *= 1e6
    elif scale == "billion":
        value *= 1e9
    return value


def parse_percent(text: str) -> float:
    """``"137.1%"`` -> 1.371 ; ``"0.020%"`` -> 0.0002 (decimal fraction)."""
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*%", text)
    if not match:
        raise DataExtractionError(f"not a percentage: {text!r}")
    return float(match.group(1)) / 100.0


def parse_spread_bps(text: str) -> float:
    """``"Benchmark + 1.48%"`` -> 148.0 (basis points)."""
    match = re.search(r"\+\s*(\d+(?:\.\d+)?)\s*%", text)
    if not match:
        raise DataExtractionError(f"not a spread over a benchmark: {text!r}")
    return round(float(match.group(1)) * 100.0, 6)


def parse_date(text: str) -> date:
    """``"February 24, 2025"`` or ISO ``"2025-02-24"`` -> date."""
    text = text.strip().rstrip(".")
    for fmt in ("%B %d, %Y", "%B %d %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise DataExtractionError(f"not a date: {text!r}")


def parse_month_year(text: str) -> tuple[int, int]:
    """``"April 2029"`` -> (2029, 4)."""
    match = re.search(r"([A-Za-z]+),?\s+(\d{4})", text)
    if not match or match.group(1).lower() not in MONTHS:
        raise DataExtractionError(f"not a month-year: {text!r}")
    return int(match.group(2)), MONTHS[match.group(1).lower()]


def parse_yes_no(text: str) -> bool:
    """``"Yes"`` / ``"No"`` -> bool."""
    value = text.strip().lower()
    if value in {"yes", "y", "true"}:
        return True
    if value in {"no", "n", "false"}:
        return False
    raise DataExtractionError(f"not a yes/no value: {text!r}")


__all__ = [
    "MONTHS",
    "parse_date",
    "parse_money",
    "parse_month_year",
    "parse_percent",
    "parse_spread_bps",
    "parse_yes_no",
]
