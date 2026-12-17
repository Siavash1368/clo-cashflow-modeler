"""Concentration Limitations (obligor, industry, asset type, rating, domicile).

Each supported limitation key maps to a measurement function returning the
observed share of the measurement base. The base is the Collateral Principal
Amount: performing par + principal cash, with Defaulted Obligations included
at their carrying balance (MFIC §1.1 "Collateral Principal Amount", proviso
for Concentration Limitations; the Defaulted Obligation Balance is
approximated by the lesser of Market Value and the recovery-rate value, A-014).

Supported keys (thresholds are fractions of the base):

==============================  ==========================================  =====
key                             measure                                     type
==============================  ==========================================  =====
``min_senior_secured``          first-lien loans + cash                     min
``max_second_lien_fllo``        second lien + first-lien last-out           max
``max_single_obligor``          largest obligor (after exceptions)          max
``top_obligor_exception``       limit for the ``top_obligor_exception_count`` largest obligors
``max_ccc``                     CCC Collateral Obligations                  max
``max_fixed_rate``              fixed-rate obligations                      max
``max_single_industry``         industries beyond the 3 largest             max
``max_largest_industry``        largest industry                            max
``max_second_largest_industry`` second largest industry                     max
``max_third_largest_industry``  third largest industry                      max
``max_discount_obligations``    Discount Obligations                        max
``max_cov_lite``                Cov-Lite Loans                              max
``max_non_us``                  obligors domiciled outside the US           max
``max_canada``                  obligors domiciled in Canada                max
==============================  ==========================================  =====
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from clo_modeler.collateral.loan import Loan
from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.conventions import Money, RateType
from clo_modeler.core.results import CheckOutcome

MAX_TESTS = {
    "max_second_lien_fllo",
    "max_single_obligor",
    "max_ccc",
    "max_fixed_rate",
    "max_single_industry",
    "max_largest_industry",
    "max_second_largest_industry",
    "max_third_largest_industry",
    "max_discount_obligations",
    "max_cov_lite",
    "max_non_us",
    "max_canada",
}
MIN_TESTS = {"min_senior_secured"}
PARAMETER_KEYS = {"top_obligor_exception", "top_obligor_exception_count"}


@dataclass(frozen=True, slots=True)
class _Measures:
    base: Money
    shares: dict[str, float]


class ConcentrationTests:
    """Evaluates the indenture's Concentration Limitations.

    Attributes:
        limits: Mapping from limitation key to threshold (fraction of the base).
        source: Contractual citation attached to each outcome.
        discount_thresholds: ``(high_rating, low_rating)`` purchase-price
            thresholds for Discount Obligations.
        defaulted_price: Market price used for the defaulted carrying balance.

    State ownership: none.
    """

    def __init__(
        self,
        limits: Mapping[str, float] | None = None,
        *,
        source: str | None = None,
        discount_thresholds: tuple[float, float] = (0.80, 0.85),
        defaulted_price: float = 0.40,
    ) -> None:
        self.limits: dict[str, float] = dict(limits or {})
        unknown = set(self.limits) - MAX_TESTS - MIN_TESTS - PARAMETER_KEYS
        if unknown:
            raise ValueError(f"unsupported concentration limitation keys: {sorted(unknown)}")
        self.source = source
        self.discount_thresholds = discount_thresholds
        self.defaulted_price = defaulted_price

    # ----------------------------------------------------------- measures
    def _defaulted_balance(self, loan: Loan) -> Money:
        rr = loan.terms.agency_recovery_rate
        price = min(rr, self.defaulted_price) if rr is not None else self.defaulted_price
        return loan.state.defaulted_par * price

    def _measure(self, pool: CollateralPool, principal_cash: Money) -> _Measures:
        performing = pool.performing_loans()
        base = sum(loan.state.current_par for loan in performing) + principal_cash
        base += sum(self._defaulted_balance(loan) for loan in pool)
        if base <= 0:
            return _Measures(0.0, {})

        def share(pred: Callable[[Loan], bool]) -> float:
            return sum(loan.state.current_par for loan in performing if pred(loan)) / base

        obligor: dict[str, float] = defaultdict(float)
        industry: dict[str, float] = defaultdict(float)
        for loan in performing:
            obligor[loan.terms.obligor] += loan.state.current_par / base
            industry[loan.terms.industry or "Unclassified"] += loan.state.current_par / base
        ob_sorted = sorted(obligor.values(), reverse=True)
        ind_sorted = [*sorted(industry.values(), reverse=True), 0.0, 0.0, 0.0, 0.0]
        n_exc = int(self.limits.get("top_obligor_exception_count", 0))
        hi, lo = self.discount_thresholds
        shares = {
            "min_senior_secured": share(lambda x: (x.terms.lien or "first_lien") == "first_lien")
            + principal_cash / base,
            "max_second_lien_fllo": share(
                lambda x: x.terms.lien in {"second_lien", "first_lien_last_out"}
            ),
            "max_single_obligor": ob_sorted[n_exc] if len(ob_sorted) > n_exc else 0.0,
            "top_obligor_exception": ob_sorted[0] if ob_sorted else 0.0,
            "max_ccc": share(lambda x: x.is_ccc()),
            "max_fixed_rate": share(lambda x: x.terms.rate_type is RateType.FIXED),
            "max_largest_industry": ind_sorted[0],
            "max_second_largest_industry": ind_sorted[1],
            "max_third_largest_industry": ind_sorted[2],
            "max_single_industry": ind_sorted[3],
            "max_discount_obligations": share(lambda x: x.is_discount_obligation(hi, lo)),
            "max_cov_lite": share(lambda x: bool(x.terms.is_cov_lite)),
            "max_non_us": share(lambda x: (x.terms.country or "US") != "US"),
            "max_canada": share(lambda x: x.terms.country == "CA"),
        }
        return _Measures(base, shares)

    def evaluate(self, pool: CollateralPool, principal_cash: Money = 0.0) -> list[CheckOutcome]:
        """Evaluate every configured limitation against ``pool``.

        Output: one ``CheckOutcome`` per limitation with observed share,
        threshold, pass/fail and margin. State mutation: none.
        """
        measures = self._measure(pool, principal_cash)
        out: list[CheckOutcome] = []
        for key, threshold in self.limits.items():
            if key == "top_obligor_exception_count":
                continue
            observed = measures.shares.get(key, 0.0)
            is_min = key in MIN_TESTS
            passed = observed >= threshold - 1e-12 if is_min else observed <= threshold + 1e-12
            margin = observed - threshold if is_min else threshold - observed
            out.append(
                CheckOutcome(
                    name=key,
                    value=observed,
                    threshold=threshold,
                    passed=passed,
                    margin=margin,
                    detail=(
                        f"{'minimum' if is_min else 'maximum'} {threshold:.2%} of the "
                        f"Collateral Principal Amount; observed {observed:.2%}"
                    ),
                    source=self.source,
                    category="concentration",
                    data={"base": measures.base},
                )
            )
        return out

    def evaluate_with_purchase(
        self, pool: CollateralPool, candidate: Loan, principal_cash: Money = 0.0
    ) -> list[CheckOutcome]:
        """Pro-forma evaluation including a candidate purchase (maintain-or-improve).

        The candidate is added to a copy of ``pool`` and the purchase price is
        deducted from principal cash. A limitation passes if it is satisfied
        after the purchase, or — if it was already failing — the observed
        share is maintained or improved (MFIC "Concentration Limitations"
        lead-in). State mutation: none.
        """
        before = {c.name: c for c in self.evaluate(pool, principal_cash)}
        trial = pool.copy()
        trial.add_loan(candidate.copy())
        cost = candidate.state.current_par * candidate.terms.purchase_price
        after = self.evaluate(trial, max(principal_cash - cost, 0.0))
        out = []
        for check in after:
            prior = before.get(check.name)
            improved = (
                prior is not None
                and prior.margin is not None
                and check.margin is not None
                and check.margin >= prior.margin - 1e-12
            )
            passed = bool(check.passed) or improved
            out.append(
                CheckOutcome(
                    name=check.name,
                    value=check.value,
                    threshold=check.threshold,
                    passed=passed,
                    margin=check.margin,
                    detail=check.detail + ("" if check.passed else " (maintain-or-improve)"),
                    source=check.source,
                    category="concentration_pro_forma",
                    data={"before": prior.value if prior else None},
                )
            )
        return out


__all__ = ["ConcentrationTests"]
