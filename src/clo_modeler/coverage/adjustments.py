"""Adjusted Collateral Principal Amount (the OC-test numerator).

Implements the MFIC definition (Indenture §1.1 "Adjusted Collateral Principal
Amount") at loan level:

(a) Aggregate Principal Balance of Collateral Obligations other than Defaulted,
    Long-Dated and Discount Obligations; plus
(b) Principal Proceeds on deposit (principal cash); plus
(c) for Defaulted Obligations, the lesser of the S&P and Fitch Collateral
    Values, each the lesser of (recovery rate x par) and Market Value — with a
    single loan-level ``agency_recovery_rate`` input standing in for both
    agency recovery rates (A-014) — and zero once held in default for more
    than ``defaulted_zero_after_years``; plus
(d) Discount Obligations at purchase price x principal balance; plus
(e) Long-Dated Obligations: lesser of Market Value and 70% of par when
    maturing within two years after the notes' Stated Maturity, otherwise 0;
    minus
(f) the Excess CCC Adjustment Amount: CCC Excess = CCC par above
    ``ccc_excess_threshold`` x Collateral Principal Amount, composed of the CCC
    obligations with the lowest Market Value; adjustment = excess par minus
    the Market Value of that par.

An obligation falling in more than one category is valued at the category
giving the lowest amount (definition proviso): a CCC-Excess loan that is also
a Discount or Long-Dated Obligation is valued at the minimum of the candidate
values.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from clo_modeler.collateral.loan import Loan
from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.conventions import Money
from clo_modeler.core.terms import CollateralTerms
from clo_modeler.exceptions import UnverifiedTermError


@dataclass(frozen=True, slots=True)
class AdjustedParBreakdown:
    """Components of the Adjusted Collateral Principal Amount."""

    performing_par: Money
    principal_cash: Money
    defaulted_carrying_value: Money
    discount_carrying_value: Money
    long_dated_carrying_value: Money
    ccc_excess_par: Money
    excess_ccc_adjustment: Money
    adjusted_par: Money
    collateral_principal_amount: Money


class CollateralAdjustments:
    """Computes the adjusted par used as the OC-test numerator.

    Attributes:
        pool: Collateral pool (read only).
        terms: Collateral definitions (thresholds) — required.
        defaulted_price: Market price of defaulted par (scenario assumption).
        stated_maturity: Earliest Stated Maturity of the secured notes
            (Long-Dated Obligation test); ``None`` disables category (e).
        as_of: Determination date (three-year defaulted-asset rule).

    State ownership: none.
    """

    def __init__(
        self,
        pool: CollateralPool,
        terms: CollateralTerms | None = None,
        *,
        defaulted_price: float = 0.40,
        stated_maturity: date | None = None,
        as_of: date | None = None,
    ) -> None:
        self.pool = pool
        self.terms = terms
        self.defaulted_price = defaulted_price
        self.stated_maturity = stated_maturity
        self.as_of = as_of

    # ---------------------------------------------------------- utilities
    def _require_terms(self) -> CollateralTerms:
        if self.terms is None or self.terms.ccc_excess_threshold is None:
            raise UnverifiedTermError(
                "CollateralAdjustments requires CollateralTerms with a CCC excess threshold"
            )
        return self.terms

    def _is_discount(self, loan: Loan) -> bool:
        t = self._require_terms()
        if t.discount_threshold_high_rating is None or t.discount_threshold_low_rating is None:
            return False
        return loan.is_discount_obligation(
            t.discount_threshold_high_rating, t.discount_threshold_low_rating
        )

    def _long_dated_value(self, loan: Loan) -> float | None:
        """Per-unit-par value if Long-Dated, else ``None``."""
        if self.stated_maturity is None or loan.terms.maturity_date <= self.stated_maturity:
            return None
        two_years_after = date(
            self.stated_maturity.year + 2, self.stated_maturity.month, self.stated_maturity.day
        )
        if loan.terms.maturity_date <= two_years_after:
            return min(loan.state.market_price or 1.0, 0.70)
        return 0.0

    def _base_unit_value(self, loan: Loan) -> float:
        """Per-unit-par value of performing par before the CCC Excess adjustment."""
        candidates = [1.0]
        if self._is_discount(loan):
            candidates.append(loan.terms.purchase_price)
        long_dated = self._long_dated_value(loan)
        if long_dated is not None:
            candidates.append(long_dated)
        return min(candidates)

    def collateral_principal_amount(self, principal_cash: Money = 0.0) -> Money:
        """Collateral Principal Amount: performing par + principal cash."""
        return self.pool.calculate_par_balance() + principal_cash

    def ccc_excess_allocation(self, principal_cash: Money = 0.0) -> dict[str, Money]:
        """Par of each CCC loan included in the CCC Excess (lowest Market Value first)."""
        t = self._require_terms()
        threshold = t.ccc_excess_threshold or 0.0
        ccc = [loan for loan in self.pool.performing_loans() if loan.is_ccc()]
        excess = sum(loan.state.current_par for loan in ccc) - threshold * (
            self.collateral_principal_amount(principal_cash)
        )
        allocation: dict[str, Money] = {}
        if excess <= 0:
            return allocation
        for loan in sorted(ccc, key=lambda x: (x.state.market_price or 1.0, x.loan_id)):
            take = min(loan.state.current_par, excess)
            allocation[loan.loan_id] = take
            excess -= take
            if excess <= 1e-9:
                break
        return allocation

    # ----------------------------------------------------- adjustments
    def calculate_ccc_adjustment(self, principal_cash: Money = 0.0) -> Money:
        """Excess CCC Adjustment Amount: CCC Excess par minus its Market Value."""
        allocation = self.ccc_excess_allocation(principal_cash)
        return float(
            sum(
                par * (1.0 - (self.pool.get(loan_id).state.market_price or 1.0))
                for loan_id, par in allocation.items()
            )
        )

    def defaulted_carrying_value(self, loan: Loan) -> Money:
        """Carrying value of ``loan``'s defaulted par (clause (c))."""
        par = loan.state.defaulted_par
        if par <= 0:
            return 0.0
        t = self._require_terms()
        if (
            t.defaulted_zero_after_years is not None
            and self.as_of is not None
            and loan.state.default_date is not None
            and (self.as_of - loan.state.default_date).days / 365.25 > t.defaulted_zero_after_years
        ):
            return 0.0
        rr = loan.terms.agency_recovery_rate
        unit = self.defaulted_price if rr is None else min(rr, self.defaulted_price)
        return par * unit

    def calculate_defaulted_asset_adjustment(self) -> Money:
        """Reduction from carrying Defaulted Obligations at their collateral value.

        ``defaulted par - carrying value`` (>= 0).
        """
        return float(
            sum(
                loan.state.defaulted_par - self.defaulted_carrying_value(loan) for loan in self.pool
            )
        )

    def calculate_discount_obligation_adjustment(self) -> Money:
        """Reduction from carrying Discount Obligations at purchase price (par - value)."""
        return float(
            sum(
                loan.state.current_par * (1.0 - loan.terms.purchase_price)
                for loan in self.pool.performing_loans()
                if self._is_discount(loan)
            )
        )

    def breakdown(self, principal_cash: Money = 0.0) -> AdjustedParBreakdown:
        """Full component breakdown of the Adjusted Collateral Principal Amount."""
        allocation = self.ccc_excess_allocation(principal_cash)
        performing = discount = long_dated = 0.0
        ccc_adj = 0.0
        total_value = 0.0
        for loan in self.pool.performing_loans():
            par = loan.state.current_par
            base_unit = self._base_unit_value(loan)
            excess_par = allocation.get(loan.loan_id, 0.0)
            mv = loan.state.market_price if loan.state.market_price is not None else 1.0
            # non-excess par at its category value; excess par at min(category, MV)
            value = (par - excess_par) * base_unit + excess_par * min(base_unit, mv)
            total_value += value
            if self._is_discount(loan):
                discount += value
            elif self._long_dated_value(loan) is not None:
                long_dated += value
            else:
                performing += par
                ccc_adj += excess_par * (1.0 - min(base_unit, mv))
        defaulted_value = float(sum(self.defaulted_carrying_value(loan) for loan in self.pool))
        adjusted = total_value + principal_cash + defaulted_value
        return AdjustedParBreakdown(
            performing_par=performing,
            principal_cash=principal_cash,
            defaulted_carrying_value=defaulted_value,
            discount_carrying_value=discount,
            long_dated_carrying_value=long_dated,
            ccc_excess_par=float(sum(allocation.values())),
            excess_ccc_adjustment=ccc_adj,
            adjusted_par=adjusted,
            collateral_principal_amount=self.collateral_principal_amount(principal_cash),
        )

    def calculate_adjusted_par(self, principal_cash: Money = 0.0) -> Money:
        """Adjusted Collateral Principal Amount (OC numerator).

        Inputs: principal cash balance. Output: amount. State mutation: none.
        """
        return self.breakdown(principal_cash).adjusted_par


__all__ = ["AdjustedParBreakdown", "CollateralAdjustments"]
