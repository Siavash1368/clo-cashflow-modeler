"""Security-level analytics on projected tranche cash flows.

Conventions (docs/ASSUMPTIONS.md A-025):

* Time is measured in years from the settlement date (default: the Closing
  Date) on an ACT/365 basis; cash flows are irregularly dated.
* PV / IRR use annual compounding on those dated flows:
  ``PV(y) = sum CF_k / (1 + y) ** t_k``.
* Discount margin discounts at the projected reference rate plus margin,
  compounded each accrual period on ACT/360 (the note's own convention):
  ``DF_k = prod_j 1 / (1 + (r_j + DM) * dcf_j)``.
* WAL = ``sum t_k P_k / sum P_k`` with ``P_k`` the principal (incl. repaid
  Deferred Interest) actually received; when principal is not fully repaid the
  denominator convention is reported and ``principal_loss`` gives the shortfall.
* Roots are found with Brent's method on a bracketed interval; if no sign
  change exists the result is ``nan`` with a reason — never a fabricated number.
  Multiple sign changes in the cash flow vector (possible non-unique IRR) are
  flagged.

No credit rating assignment is performed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from clo_modeler.core.conventions import DayCountConvention, year_fraction
from clo_modeler.core.results import SimulationResult


@dataclass(frozen=True, slots=True)
class SolverResult:
    """Root-finding outcome with diagnostics."""

    value: float
    converged: bool
    reason: str = ""
    sign_changes: int = 0

    def __float__(self) -> float:
        return self.value


def _sign_changes(values: list[float]) -> int:
    signs = [np.sign(v) for v in values if abs(v) > 1e-9]
    return sum(1 for a, b in pairwise(signs) if a != b)


class TrancheAnalytics:
    """Yield, WAL, duration and loss metrics for one tranche of a simulation.

    Attributes:
        result: Simulation output.
        tranche_id: Tranche to analyse.
        settlement_date: Valuation date (default: closing date of the run).
    """

    def __init__(
        self, result: SimulationResult, tranche_id: str, settlement_date: date | None = None
    ) -> None:
        if tranche_id not in result.tranche_ids:
            raise KeyError(f"unknown tranche {tranche_id!r}")
        self.result = result
        self.tranche_id = tranche_id
        settlement = settlement_date or result.closing_date
        if settlement is None:
            raise ValueError("a settlement date is required")
        self.settlement_date = settlement
        self.original_balance = result.original_balances.get(tranche_id, 0.0)
        self.is_subordinated = tranche_id in result.subordinated_ids

    # ------------------------------------------------------------ cash flows
    def cashflow_table(self) -> pd.DataFrame:
        """Period table: dates, times, interest, principal, total, balance, factor,
        cumulative amounts, shortfalls and deferred interest."""
        frame = self.result.tranche_cashflows()
        frame = frame[frame["tranche_id"] == self.tranche_id].copy()
        frame["principal_received"] = frame["principal_paid"] + frame["deferred_interest_paid"]
        frame["interest_received"] = frame["interest_paid"] + frame["residual_paid"]
        frame["total_received"] = frame["principal_received"] + frame["interest_received"]
        frame["t_years"] = [
            year_fraction(self.settlement_date, d, DayCountConvention.ACT_365)
            for d in frame["payment_date"]
        ]
        frame["cumulative_principal"] = frame["principal_received"].cumsum()
        frame["cumulative_interest"] = frame["interest_received"].cumsum()
        frame = frame[frame["payment_date"] > self.settlement_date]
        return frame.reset_index(drop=True)

    def _flows(self) -> tuple[np.ndarray, np.ndarray]:
        table = self.cashflow_table()
        return table["t_years"].to_numpy(float), table["total_received"].to_numpy(float)

    # --------------------------------------------------------------- metrics
    def weighted_average_life(self, denominator: str = "received") -> float:
        """Principal-weighted average time to repayment, in years.

        ``denominator="received"`` divides by principal actually received;
        ``"original"`` divides by the original balance (unpaid principal then
        contributes nothing, lowering the WAL). Subordinated notes have no
        principal schedule and return ``nan``.
        """
        if self.is_subordinated:
            return float("nan")
        table = self.cashflow_table()
        principal = table["principal_received"].to_numpy(float)
        times = table["t_years"].to_numpy(float)
        numerator = float((times * principal).sum())
        if denominator == "received":
            base = float(principal.sum())
        elif denominator == "original":
            base = self.original_balance
        else:
            raise ValueError("denominator must be 'received' or 'original'")
        return numerator / base if base > 0 else float("nan")

    def present_value(self, annual_rate: float) -> float:
        """PV at an annually compounded yield (ACT/365 times from settlement)."""
        t, cf = self._flows()
        return float((cf / (1.0 + annual_rate) ** t).sum())

    def irr(self, price: float = 1.0, lo: float = -0.95, hi: float = 5.0) -> SolverResult:
        """Annual IRR equating PV to ``price x original balance`` (Brent's method)."""
        t, cf = self._flows()
        outlay = price * self.original_balance
        values = [-outlay, *cf.tolist()]
        changes = _sign_changes(values)
        if outlay <= 0 or cf.sum() <= 0:
            return SolverResult(float("nan"), False, "no positive cash flows or outlay", changes)

        def f(y: float) -> float:
            return float((cf / (1.0 + y) ** t).sum()) - outlay

        f_lo, f_hi = f(lo), f(hi)
        if f_lo * f_hi > 0:
            return SolverResult(float("nan"), False, "no sign change in bracket", changes)
        root = brentq(f, lo, hi, xtol=1e-12, maxiter=500)
        reason = "possible non-unique IRR (multiple sign changes)" if changes > 1 else ""
        return SolverResult(float(root), True, reason, changes)

    def yield_to_maturity(self, price: float = 1.0) -> float:
        """Internal rate of return at ``price`` (fraction of par); ``nan`` if none."""
        return self.irr(price).value

    def _dm_discount_factors(self, margin: float) -> np.ndarray:
        factors = []
        df = 1.0
        for p in self.result.periods:
            if p.payment_date is None or p.payment_date <= self.settlement_date:
                continue
            start = max(p.accrual_start or self.settlement_date, self.settlement_date)
            dcf = year_fraction(start, p.payment_date, DayCountConvention.ACT_360)
            df /= 1.0 + ((p.reference_rate or 0.0) + margin) * dcf
            factors.append(df)
        return np.array(factors)

    def discount_margin(self, price: float = 1.0) -> SolverResult:
        """Spread over the projected reference curve equating PV to ``price``.

        Meaningful for floating-rate secured classes; returns ``nan`` for the
        subordinated notes. Bracket: -10% to +50%.
        """
        if self.is_subordinated:
            return SolverResult(float("nan"), False, "not meaningful for subordinated notes")
        _, cf = self._flows()
        outlay = price * self.original_balance

        def f(m: float) -> float:
            return float((cf * self._dm_discount_factors(m)).sum()) - outlay

        lo, hi = -0.10, 0.50
        if f(lo) * f(hi) > 0:
            return SolverResult(float("nan"), False, "no sign change in bracket")
        return SolverResult(float(brentq(f, lo, hi, xtol=1e-12, maxiter=500)), True)

    def modified_duration(self, price: float = 1.0, bump: float = 1e-4) -> float:
        """Modified duration from a symmetric yield bump around the IRR at ``price``."""
        y = self.irr(price)
        if not y.converged:
            return float("nan")
        p0 = self.present_value(y.value)
        up, down = self.present_value(y.value + bump), self.present_value(y.value - bump)
        return (down - up) / (2.0 * bump * p0) if p0 > 0 else float("nan")

    def principal_loss(self) -> float:
        """Unrecovered principal (incl. capitalised Deferred Interest) / original balance."""
        if self.is_subordinated or self.original_balance <= 0:
            return float("nan")
        final_balance = self.result.periods[-1].tranche_balances.get(self.tranche_id, 0.0)
        return final_balance / self.original_balance

    def total_interest_shortfall(self) -> float:
        """Unpaid non-deferrable interest at the end of the projection."""
        return self.result.periods[-1].tranche_interest_shortfall.get(self.tranche_id, 0.0)

    def total_deferred_interest(self) -> float:
        """Interest deferred (capitalised) over the projection."""
        return float(
            sum(p.tranche_interest_deferred.get(self.tranche_id, 0.0) for p in self.result.periods)
        )

    def first_shortfall_date(self) -> date | None:
        """First Payment Date with an interest shortfall or deferral, else ``None``."""
        for p in self.result.periods:
            if (
                p.tranche_interest_shortfall.get(self.tranche_id, 0.0) > 1.0
                or p.tranche_interest_deferred.get(self.tranche_id, 0.0) > 1.0
            ):
                return p.payment_date
        return None

    def redemption_date(self) -> date | None:
        """First Payment Date on which the balance is fully repaid (``None`` if never)."""
        if self.is_subordinated:
            return None
        for p in self.result.periods:
            if p.tranche_balances.get(self.tranche_id, 0.0) <= 1.0:
                return p.payment_date
        return None

    def time_to_redemption(self) -> float:
        """Years from settlement to full repayment (``nan`` if not repaid)."""
        d = self.redemption_date()
        return year_fraction(self.settlement_date, d, DayCountConvention.ACT_365) if d else math.nan

    def summary(self, price: float = 1.0) -> dict[str, Any]:
        """Headline security metrics (rounded only for display by the caller)."""
        irr = self.irr(price)
        dm = self.discount_margin(price)
        table = self.cashflow_table()
        return {
            "tranche_id": self.tranche_id,
            "original_balance": self.original_balance,
            "total_interest": float(table["interest_received"].sum()),
            "total_principal": float(table["principal_received"].sum()),
            "wal_years": self.weighted_average_life(),
            "irr": irr.value,
            "irr_note": irr.reason,
            "discount_margin": dm.value,
            "modified_duration": self.modified_duration(price),
            "principal_loss": self.principal_loss(),
            "deferred_interest": self.total_deferred_interest(),
            "interest_shortfall": self.total_interest_shortfall(),
            "first_shortfall_date": self.first_shortfall_date(),
            "redemption_date": self.redemption_date(),
        }


__all__ = ["SolverResult", "TrancheAnalytics"]
