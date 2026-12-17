"""Portfolio-level metrics used by collateral quality and concentration tests.

Methodology notes (docs/ASSUMPTIONS.md A-013):

* WAS, WAC, WAL and WARR follow the generic par-weighted definitions
  (e.g. ``WAS = sum(B_i s_i) / sum(B_i)`` over performing floating-rate loans);
  Defaulted Obligations are excluded, as in the MFIC definitions of
  "Weighted Average Floating Spread" and "Weighted Average Fitch Recovery Rate".
  Floor benefit and Excess Weighted Average Coupon credits are not applied.
* WARF uses :data:`ILLUSTRATIVE_RATING_FACTORS`, a publicly circulated
  idealized rating-factor scale keyed on S&P-style ratings. It is **not** the
  Fitch Rating Factor or S&P CDO Monitor methodology the MFIC indenture uses;
  those agency models are not reproduced.
* The diversity measure is an *illustrative* effective-number-of-obligors
  (inverse Herfindahl) statistic, not an agency Diversity Score.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from datetime import date
from typing import Any

from clo_modeler.collateral.loan import Loan
from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.conventions import RateType, bps_to_decimal

ILLUSTRATIVE_RATING_FACTORS: Mapping[str, int] = {
    "AAA": 1,
    "AA+": 10,
    "AA": 20,
    "AA-": 40,
    "A+": 70,
    "A": 120,
    "A-": 180,
    "BBB+": 260,
    "BBB": 360,
    "BBB-": 610,
    "BB+": 940,
    "BB": 1350,
    "BB-": 1766,
    "B+": 2220,
    "B": 2720,
    "B-": 3490,
    "CCC+": 4770,
    "CCC": 6500,
    "CCC-": 8070,
    "CC": 10000,
    "C": 10000,
    "SD": 10000,
    "D": 10000,
}
"""Illustrative idealized rating factors (S&P-style rating keys). Configurable;
not an official agency table for this transaction."""


def _weighted_average(pairs: list[tuple[float, float]]) -> float:
    total = sum(w for w, _ in pairs)
    if total <= 0:
        return float("nan")
    return sum(w * v for w, v in pairs) / total


class PortfolioMetrics:
    """Computes WAS, WAC, WARF, WAL, WARR, diversity and distributions for a pool.

    Attributes:
        pool: Collateral pool (read only).
        rating_factors: Rating -> factor mapping used by :meth:`calculate_warf`.

    State ownership: none — reads the pool passed in.
    """

    def __init__(
        self, pool: CollateralPool, rating_factors: Mapping[str, int] | None = None
    ) -> None:
        self.pool = pool
        self.rating_factors = dict(rating_factors or ILLUSTRATIVE_RATING_FACTORS)

    # ------------------------------------------------------------- helpers
    def _performing(self) -> list[Loan]:
        return self.pool.performing_loans()

    def aggregate_par(self) -> float:
        """Aggregate performing par (excludes Defaulted Obligations)."""
        return self.pool.calculate_par_balance()

    # ------------------------------------------------------------ averages
    def calculate_was(self) -> float:
        """Weighted Average Spread of performing floating-rate loans (decimal).

        ``WAS = sum(B_i * s_i) / sum(B_i)``. Returns ``nan`` if no floating par.
        """
        pairs = [
            (loan.state.current_par, bps_to_decimal(loan.terms.spread_bps or 0.0))
            for loan in self._performing()
            if loan.terms.rate_type is RateType.FLOATING
        ]
        return _weighted_average(pairs)

    def calculate_wac(self) -> float:
        """Weighted Average Coupon of performing fixed-rate loans (decimal, ``nan`` if none)."""
        pairs = [
            (loan.state.current_par, loan.terms.fixed_coupon or 0.0)
            for loan in self._performing()
            if loan.terms.rate_type is RateType.FIXED
        ]
        return _weighted_average(pairs)

    def calculate_warf(self) -> float:
        """Weighted Average Rating Factor using ``rating_factors`` (illustrative).

        Unrated / unmapped loans raise ``KeyError`` (no silent default).
        """
        pairs = []
        for loan in self._performing():
            rating = loan.rating_sp
            if rating is None or rating not in self.rating_factors:
                raise KeyError(f"loan {loan.loan_id}: no rating factor for {rating!r}")
            pairs.append((loan.state.current_par, float(self.rating_factors[rating])))
        return _weighted_average(pairs)

    def calculate_wal(self, as_of: date) -> float:
        """Weighted Average Life (years) as of ``as_of`` from scheduled principal.

        Each loan contributes its remaining amortization instalments (scaled to
        current par) and the balloon at maturity, timed in years (ACT/365).
        ``WAL = sum(t_k P_k) / sum(P_k)``. Prepayments are not assumed.
        """
        numerator = denominator = 0.0
        for loan in self._performing():
            par = loan.state.current_par
            remaining = par
            scheduled_balance = loan.terms.original_par
            for d, amount in loan.terms.amortization:
                if d <= as_of:
                    scheduled_balance -= amount
                    continue
                if d >= loan.terms.maturity_date or scheduled_balance <= 0:
                    break
                pay = min(amount * par / scheduled_balance, remaining)
                scheduled_balance -= amount
                numerator += pay * max((d - as_of).days / 365.0, 0.0)
                remaining -= pay
            numerator += remaining * max((loan.terms.maturity_date - as_of).days / 365.0, 0.0)
            denominator += par
        return numerator / denominator if denominator > 0 else float("nan")

    def calculate_warr(self) -> float:
        """Weighted Average Recovery Rate from loan-level ``agency_recovery_rate`` inputs.

        Loans without a recovery-rate input raise ``KeyError``.
        """
        pairs = []
        for loan in self._performing():
            if loan.terms.agency_recovery_rate is None:
                raise KeyError(f"loan {loan.loan_id}: agency_recovery_rate missing")
            pairs.append((loan.state.current_par, loan.terms.agency_recovery_rate))
        return _weighted_average(pairs)

    def calculate_diversity(self) -> float:
        """Illustrative diversity: effective number of obligors = 1 / HHI.

        ``HHI = sum(w_j^2)`` over obligor par weights. Not an agency Diversity Score.
        """
        weights = self.obligor_concentrations()
        hhi = sum(w * w for w in weights.values())
        return 1.0 / hhi if hhi > 0 else 0.0

    def industry_diversity(self) -> float:
        """Illustrative effective number of industries = 1 / HHI of industry weights."""
        weights = self.industry_distribution()
        hhi = sum(w * w for w in weights.values())
        return 1.0 / hhi if hhi > 0 else 0.0

    # -------------------------------------------------------- distributions
    def _distribution(self, key: Any) -> dict[str, float]:
        par = self.aggregate_par()
        buckets: dict[str, float] = defaultdict(float)
        for loan in self._performing():
            buckets[str(key(loan))] += loan.state.current_par
        if par <= 0:
            return {}
        return dict(sorted(((k, v / par) for k, v in buckets.items()), key=lambda kv: -kv[1]))

    def rating_distribution(self) -> dict[str, float]:
        """Share of performing par by current S&P-style rating."""
        return self._distribution(lambda loan: loan.rating_sp or "NR")

    def industry_distribution(self) -> dict[str, float]:
        """Share of performing par by industry (largest first)."""
        return self._distribution(lambda loan: loan.terms.industry or "Unclassified")

    def obligor_concentrations(self) -> dict[str, float]:
        """Share of performing par by obligor (largest first)."""
        return self._distribution(lambda loan: loan.terms.obligor)

    def maturity_distribution(self) -> dict[str, float]:
        """Share of performing par by maturity year."""
        return dict(sorted(self._distribution(lambda loan: loan.terms.maturity_date.year).items()))

    def ccc_exposure(self) -> float:
        """Share of performing par that is a CCC Collateral Obligation."""
        par = self.aggregate_par()
        ccc = sum(loan.state.current_par for loan in self._performing() if loan.is_ccc())
        return ccc / par if par > 0 else 0.0

    def defaulted_exposure(self) -> float:
        """Defaulted par / (performing + defaulted par)."""
        total = self.pool.calculate_par_balance(include_defaulted=True)
        return self.pool.defaulted_balance() / total if total > 0 else 0.0

    def floating_rate_exposure(self) -> float:
        """Share of performing par paying a floating rate."""
        par = self.aggregate_par()
        flt = sum(
            loan.state.current_par
            for loan in self._performing()
            if loan.terms.rate_type is RateType.FLOATING
        )
        return flt / par if par > 0 else 0.0

    def fixed_rate_exposure(self) -> float:
        """Share of performing par paying a fixed rate."""
        par = self.aggregate_par()
        return 1.0 - self.floating_rate_exposure() if par > 0 else 0.0

    def summary(self, as_of: date) -> dict[str, float]:
        """Headline metrics in one dictionary (reporting convenience)."""
        return {
            "n_loans": float(len(self._performing())),
            "n_obligors": float(len(self.obligor_concentrations())),
            "aggregate_par": self.aggregate_par(),
            "defaulted_par": self.pool.defaulted_balance(),
            "was": self.calculate_was(),
            "wac": self.calculate_wac(),
            "warf_illustrative": self.calculate_warf(),
            "wal_years": self.calculate_wal(as_of),
            "warr": self.calculate_warr(),
            "effective_obligors": self.calculate_diversity(),
            "effective_industries": self.industry_diversity(),
            "ccc_share": self.ccc_exposure(),
            "floating_share": self.floating_rate_exposure(),
            "largest_obligor_share": max(self.obligor_concentrations().values(), default=0.0),
            "largest_industry_share": max(self.industry_distribution().values(), default=0.0),
        }


__all__ = ["ILLUSTRATIVE_RATING_FACTORS", "PortfolioMetrics"]
