"""Reproducible SYNTHETIC collateral portfolios.

The MFIC Bethesda CLO 2 loan-level holdings are not public. To run the engine
end to end, this module generates clearly labelled synthetic loan tapes whose
*aggregate* characteristics are plausible for the stated asset class and
compliant with the configured Concentration Limitations. They are not, and
must never be presented as, the actual transaction collateral.

Two profiles are provided:

* ``middle_market`` — sized to the MFIC Target Initial Par Amount; senior
  secured middle-market loans (the sponsor disclosure, SRC-003, describes the
  collateral as "a diversified portfolio of middle-market commercial loans";
  that description is the only transaction-level fact used).
* ``bsl`` — broadly syndicated loans for the illustrative CLO.

All parameters below are assumptions (docs/ASSUMPTIONS.md A-020).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from clo_modeler.core.conventions import add_months

INDUSTRIES = (
    "Health Care Providers & Services",
    "Software",
    "Commercial Services & Supplies",
    "Diversified Consumer Services",
    "Insurance",
    "IT Services",
    "Professional Services",
    "Trading Companies & Distributors",
    "Chemicals",
    "Containers & Packaging",
    "Hotels, Restaurants & Leisure",
    "Media",
    "Machinery",
    "Building Products",
    "Aerospace & Defense",
    "Food Products",
    "Specialty Retail",
    "Electronic Equipment",
    "Diversified Telecommunication Services",
    "Auto Components",
)


@dataclass(frozen=True, slots=True)
class PortfolioProfile:
    """Distributional assumptions for a synthetic pool."""

    name: str
    n_obligors: int
    spread_range_bps: tuple[float, float]
    floor_choices: tuple[float, ...]
    rating_weights: dict[str, float]
    maturity_years: tuple[float, float]
    price_range: tuple[float, float]
    recovery_range: tuple[float, float]
    cov_lite_share: float
    second_lien_share: float
    fixed_share: float
    canada_share: float
    amortization_rate_annual: float
    max_obligor_share: float


MIDDLE_MARKET = PortfolioProfile(
    name="middle_market",
    n_obligors=130,
    spread_range_bps=(450.0, 650.0),
    floor_choices=(0.0075, 0.0075, 0.01),
    rating_weights={"BB-": 0.04, "B+": 0.16, "B": 0.40, "B-": 0.34, "CCC+": 0.06},
    maturity_years=(4.0, 6.5),
    price_range=(0.985, 1.0),
    recovery_range=(0.45, 0.55),
    cov_lite_share=0.05,
    second_lien_share=0.02,
    fixed_share=0.02,
    canada_share=0.03,
    amortization_rate_annual=0.01,
    max_obligor_share=0.022,
)

BSL = PortfolioProfile(
    name="bsl",
    n_obligors=260,
    spread_range_bps=(275.0, 450.0),
    floor_choices=(0.0, 0.0025, 0.005),
    rating_weights={"BB": 0.08, "BB-": 0.14, "B+": 0.25, "B": 0.32, "B-": 0.16, "CCC+": 0.05},
    maturity_years=(4.0, 7.0),
    price_range=(0.985, 1.0),
    recovery_range=(0.40, 0.50),
    cov_lite_share=0.60,
    second_lien_share=0.0,
    fixed_share=0.01,
    canada_share=0.02,
    amortization_rate_annual=0.01,
    max_obligor_share=0.012,
)

PROFILES = {"middle_market": MIDDLE_MARKET, "bsl": BSL}


def generate_synthetic_portfolio(
    target_par: float,
    closing_date: date,
    profile: str | PortfolioProfile = "middle_market",
    seed: int = 20250224,
) -> pd.DataFrame:
    """Generate a reproducible synthetic loan tape summing exactly to ``target_par``.

    Obligor sizes are lognormal, capped at ``max_obligor_share`` of par and
    rounded to $1,000; industries are drawn with declining weights so the top
    industries stay inside typical concentration limits. Same seed -> same tape.
    """
    prof = PROFILES[profile] if isinstance(profile, str) else profile
    rng = np.random.default_rng(seed)
    n = prof.n_obligors
    weights = rng.lognormal(mean=0.0, sigma=0.45, size=n)
    weights = weights / weights.sum()
    cap = prof.max_obligor_share
    for _ in range(50):
        over = weights > cap
        if not over.any():
            break
        excess = (weights[over] - cap).sum()
        weights[over] = cap
        weights[~over] += excess * weights[~over] / weights[~over].sum()
    par = np.round(weights * target_par / 1000.0) * 1000.0
    par[np.argmax(par)] += target_par - par.sum()

    industry_weights = np.array([1.0 / (k + 6) for k in range(len(INDUSTRIES))])
    industry_weights /= industry_weights.sum()
    ratings = list(prof.rating_weights)
    rating_p = np.array([prof.rating_weights[r] for r in ratings])
    rating_p /= rating_p.sum()

    rows = []
    for i in range(n):
        u = rng.random()
        is_fixed = u < prof.fixed_share
        lien = "second_lien" if rng.random() < prof.second_lien_share else "first_lien"
        maturity_years = rng.uniform(*prof.maturity_years)
        maturity = add_months(closing_date, int(round(maturity_years * 12)))
        spread = round(float(rng.uniform(*prof.spread_range_bps)) / 5.0) * 5.0
        if lien == "second_lien":
            spread += 250.0
        rating = str(rng.choice(ratings, p=rating_p))
        rows.append(
            {
                "loan_id": f"SYN-{prof.name[:2].upper()}-{i + 1:04d}",
                "obligor": f"Synthetic Obligor {i + 1:04d}",
                "industry": str(rng.choice(INDUSTRIES, p=industry_weights)),
                "country": "CA" if rng.random() < prof.canada_share else "US",
                "lien": lien,
                "rate_type": "fixed" if is_fixed else "floating",
                "spread_bps": None if is_fixed else spread,
                "fixed_coupon": round(float(rng.uniform(0.075, 0.095)), 4) if is_fixed else None,
                "reference_rate_floor": None if is_fixed else float(rng.choice(prof.floor_choices)),
                "day_count": "30/360" if is_fixed else "ACT/360",
                "payment_frequency_months": 3,
                "maturity_date": maturity.isoformat(),
                "original_par": float(par[i]),
                "current_par": float(par[i]),
                "purchase_price": round(float(rng.uniform(*prof.price_range)), 4),
                "rating_sp": rating,
                "rating_fitch": rating,
                "agency_recovery_rate": round(float(rng.uniform(*prof.recovery_range)), 3),
                "is_cov_lite": bool(rng.random() < prof.cov_lite_share),
                "acquisition_date": closing_date.isoformat(),
                "amortization_rate_annual": 0.0 if is_fixed else prof.amortization_rate_annual,
                "data_status": "synthetic",
            }
        )
    return pd.DataFrame(rows)


def write_synthetic_portfolio(frame: pd.DataFrame, path: Path) -> Path:
    """Write a synthetic tape as CSV (and Parquet when pyarrow is available)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    try:
        frame.to_parquet(path.with_suffix(".parquet"), index=False)
    except (ImportError, ValueError):  # pragma: no cover - optional dependency
        pass
    return path


__all__ = [
    "BSL",
    "INDUSTRIES",
    "MIDDLE_MARKET",
    "PROFILES",
    "PortfolioProfile",
    "generate_synthetic_portfolio",
    "write_synthetic_portfolio",
]
