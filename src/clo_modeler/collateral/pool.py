"""The collateral pool: an ordered collection of ``Loan`` objects."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import date
from typing import TYPE_CHECKING, Any

import numpy as np

from clo_modeler.collateral.loan import Loan
from clo_modeler.core.conventions import Money, Rate
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.exceptions import StateIntegrityError

if TYPE_CHECKING:
    import pandas as pd

CASHFLOW_KEYS = (
    "interest",
    "scheduled_principal",
    "prepayment",
    "default",
    "recovery",
    "realized_loss",
    "beginning_par",
    "ending_par",
)


class CollateralPool:
    """Container of collateral loans keyed by ``loan_id``.

    Insertion order is preserved (it determines the order in which seeded
    random draws are assigned, which keeps stochastic runs reproducible).

    State ownership: owns its ``Loan`` objects.
    """

    __slots__ = ("_loans",)

    def __init__(self, loans: Iterable[Loan] = ()) -> None:
        self._loans: dict[str, Loan] = {}
        for loan in loans:
            self.add_loan(loan)

    # ------------------------------------------------------------ container
    def __len__(self) -> int:
        return len(self._loans)

    def __iter__(self) -> Iterator[Loan]:
        return iter(self._loans.values())

    def __contains__(self, loan_id: object) -> bool:
        return loan_id in self._loans

    def __repr__(self) -> str:
        return f"CollateralPool(n_loans={len(self)})"

    def get(self, loan_id: str) -> Loan:
        """Return the loan with ``loan_id`` (raises ``KeyError`` if absent)."""
        return self._loans[loan_id]

    def add_loan(self, loan: Loan) -> None:
        """Add a loan to the pool (purchase or initial load).

        Inputs: ``Loan``. Output: none. State mutation: yes (pool membership).
        Raises :class:`StateIntegrityError` on a duplicate ``loan_id``.
        Eligibility is *not* checked here — see ``EligibilityTests``.
        """
        if loan.loan_id in self._loans:
            raise StateIntegrityError(f"loan_id {loan.loan_id!r} already in pool")
        self._loans[loan.loan_id] = loan

    def remove_loan(self, loan_id: str) -> Loan:
        """Remove and return a loan (sale, payoff or write-off).

        Inputs: ``loan_id``. Output: the removed ``Loan``. State mutation: yes.
        Raises :class:`StateIntegrityError` if the loan is not in the pool.
        Proceeds from removal are handled by the caller, not here.
        """
        try:
            return self._loans.pop(loan_id)
        except KeyError:
            raise StateIntegrityError(f"loan_id {loan_id!r} not in pool") from None

    def copy(self) -> CollateralPool:
        """Independent copy of the pool (each loan copied)."""
        return CollateralPool(loan.copy() for loan in self)

    def remove_paid_off(self) -> list[str]:
        """Drop loans with no performing par, no defaulted par and no pending recovery."""
        done = [
            loan.loan_id
            for loan in self
            if loan.state.current_par <= 0.0
            and loan.state.defaulted_par <= 0.0
            and not loan.state.pending_recoveries
        ]
        for loan_id in done:
            del self._loans[loan_id]
        return done

    # ------------------------------------------------------------ financial
    def calculate_par_balance(self, *, include_defaulted: bool = False) -> Money:
        """Aggregate principal balance of the pool.

        Purpose: numerator input to OC tests and concentration denominators.
        ``include_defaulted=False`` gives the Aggregate Principal Balance of
        Collateral Obligations other than Defaulted Obligations (performing
        par only, the basis of the "Collateral Principal Amount" before cash).
        ``include_defaulted=True`` adds defaulted par awaiting recovery (the
        Fee Basis Amount style measure). State mutation: none.
        """
        total = sum(loan.state.current_par for loan in self)
        if include_defaulted:
            total += self.defaulted_balance()
        return float(total)

    def defaulted_balance(self) -> Money:
        """Par in default awaiting recovery."""
        return float(sum(loan.state.defaulted_par for loan in self))

    def performing_loans(self) -> list[Loan]:
        """Loans with performing par outstanding."""
        return [loan for loan in self if loan.state.current_par > 0.0]

    def aggregate_cashflows(
        self,
        start: date,
        end: date,
        scenario: ScenarioAssumptions,
        period: int,
        *,
        reference_rate: Rate | None = None,
    ) -> dict[str, Money]:
        """Sum one period's loan-level cash flows into pool-level categories.

        Output: totals for interest, scheduled principal, prepayments,
        defaults, recoveries, realized losses, beginning and ending par.
        In stochastic mode a single generator seeded with
        ``(scenario.seed, period)`` draws for loans in insertion order, so the
        result is reproducible and independent of earlier periods' draws.
        State mutation: yes (via each Loan).
        """
        rng = (
            np.random.default_rng([scenario.seed, period])
            if scenario.default_mode == "stochastic"
            else None
        )
        totals = dict.fromkeys(CASHFLOW_KEYS, 0.0)
        for loan in list(self):
            flows = loan.project_period(
                start, end, scenario, period, reference_rate=reference_rate, rng=rng
            )
            for key in CASHFLOW_KEYS:
                totals[key] += flows[key]
        return totals

    def to_frame(self) -> pd.DataFrame:
        """Loan-level tape of the current pool (terms + key state fields)."""
        import pandas as pd

        rows: list[dict[str, Any]] = []
        for loan in self:
            t, s = loan.terms, loan.state
            rows.append(
                {
                    "loan_id": t.loan_id,
                    "obligor": t.obligor,
                    "industry": t.industry,
                    "country": t.country,
                    "lien": t.lien,
                    "rate_type": t.rate_type.value,
                    "spread_bps": t.spread_bps,
                    "fixed_coupon": t.fixed_coupon,
                    "reference_rate_floor": t.reference_rate_floor,
                    "maturity_date": t.maturity_date,
                    "rating_sp": loan.rating_sp,
                    "rating_fitch": loan.rating_fitch,
                    "original_par": t.original_par,
                    "current_par": s.current_par,
                    "defaulted_par": s.defaulted_par,
                    "purchase_price": t.purchase_price,
                    "market_price": s.market_price,
                    "agency_recovery_rate": t.agency_recovery_rate,
                    "is_cov_lite": t.is_cov_lite,
                    "data_status": t.data_status.value,
                }
            )
        return pd.DataFrame(rows)


__all__ = ["CASHFLOW_KEYS", "CollateralPool"]
