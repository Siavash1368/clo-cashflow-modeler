"""Financial: adjusted par, concentration, eligibility and quality tests."""

from __future__ import annotations

import math
from datetime import date

import pytest
from tests.conftest import make_loan

from clo_modeler.collateral import CollateralPool
from clo_modeler.compliance import (
    CollateralQualityTests,
    ConcentrationTests,
    EligibilityTests,
    PortfolioMetrics,
)
from clo_modeler.compliance.eligibility import EligibilityCriteria
from clo_modeler.core.terms import CollateralTerms
from clo_modeler.coverage import CollateralAdjustments, ICTest, OCTest
from clo_modeler.exceptions import UnverifiedTermError

pytestmark = pytest.mark.financial
CT = CollateralTerms(0.075, 0.80, 0.85, 3.0, 100e6)


def _ccc_pool() -> CollateralPool:
    """80m performing B, plus CCC loans of 12m (MV 60%) and 8m (MV 80%)."""
    pool = CollateralPool(
        [
            make_loan("B1", 80e6),
            make_loan("C1", 12e6, rating="CCC"),
            make_loan("C2", 8e6, rating="CCC+"),
        ]
    )
    pool.get("C1").state.market_price = 0.60
    pool.get("C2").state.market_price = 0.80
    return pool


def test_ccc_excess_lowest_market_value_first() -> None:
    """CCC par 20m - 7.5% x 100m = 12.5m excess: all 12m of C1 (MV 60%) then 0.5m of C2.
    Adjustment = 12m x 0.40 + 0.5m x 0.20 = 4,900,000; ACPA = 100m - 4.9m = 95.1m."""
    adj = CollateralAdjustments(_ccc_pool(), CT)
    assert adj.ccc_excess_allocation() == pytest.approx({"C1": 12e6, "C2": 0.5e6})
    assert adj.calculate_ccc_adjustment() == pytest.approx(4_900_000)
    assert adj.calculate_adjusted_par() == pytest.approx(95_100_000)


def test_defaulted_discount_and_long_dated_carrying_values() -> None:
    """Defaulted 10m with RR 45% and MV 40%: carried at 4m (lesser);
    discount loan 10m bought at 75 (rated B): carried at 7.5m;
    long-dated loan 10m maturing 1 year after the notes, MV 98%: min(98%, 70%) = 7m;
    plus 5m principal cash. ACPA = 60m + 4m + 7.5m + 7m + 5m = 83.5m."""
    pool = CollateralPool(
        [
            make_loan("P", 60e6),
            make_loan("D", 10e6, recovery=0.45),
            make_loan("DISC", 10e6, price=0.75),
            make_loan("LD", 10e6, maturity=date(2038, 1, 1)),
        ]
    )
    pool.get("D").apply_default(date(2025, 1, 1))
    pool.get("LD").state.market_price = 0.98
    adj = CollateralAdjustments(
        pool, CT, defaulted_price=0.40, stated_maturity=date(2037, 1, 23), as_of=date(2025, 4, 1)
    )
    b = adj.breakdown(principal_cash=5e6)
    assert b.defaulted_carrying_value == pytest.approx(4e6)
    assert b.discount_carrying_value == pytest.approx(7.5e6)
    assert b.long_dated_carrying_value == pytest.approx(7e6)
    assert b.adjusted_par == pytest.approx(83.5e6)
    assert adj.calculate_defaulted_asset_adjustment() == pytest.approx(6e6)
    assert adj.calculate_discount_obligation_adjustment() == pytest.approx(2.5e6)
    # three-year rule: defaulted value falls to zero
    late = CollateralAdjustments(pool, CT, defaulted_price=0.40, as_of=date(2028, 6, 1))
    assert late.defaulted_carrying_value(pool.get("D")) == 0.0


def test_adjustments_require_terms() -> None:
    with pytest.raises(UnverifiedTermError):
        CollateralAdjustments(_ccc_pool(), None).calculate_adjusted_par()


def test_oc_ic_edge_cases() -> None:
    oc = OCTest("OC", "A", 1.2)
    assert math.isinf(oc.calculate_ratio(10.0, 0.0))
    assert oc.evaluate(10.0, 0.0).passed is True  # classes no longer outstanding
    assert OCTest("OC", "A", None).evaluate(1.0, 1.0).passed is None  # threshold TBD
    assert oc.breach_amount(92.0, 80.0) == pytest.approx(4.0)
    ic = ICTest("IC", "A", 1.2, first_test_period=2)
    assert ic.evaluate(1.0, 1.0, 1).passed is None  # not yet applicable
    assert ic.evaluate(1.3, 1.0, 2).passed is True
    assert ic.evaluate(1.1, 1.0, 2).margin == pytest.approx(-0.1)


def test_concentration_limits_and_pro_forma() -> None:
    """Obligors 3m/2m/95x1m of 100m: largest 3%; with a 2.5% limit and one 3% exception
    slot the binding obligor is the 2nd largest (2%) -> pass."""
    loans = [make_loan("BIG", 3e6, industry="Media"), make_loan("MID", 2e6, industry="Media")]
    loans += [make_loan(f"S{i}", 1e6, industry=f"Ind{i % 10}") for i in range(95)]
    pool = CollateralPool(loans)
    tests = ConcentrationTests(
        {
            "max_single_obligor": 0.025,
            "top_obligor_exception": 0.03,
            "top_obligor_exception_count": 1,
            "max_largest_industry": 0.15,
            "max_ccc": 0.075,
        }
    )
    out = {c.name: c for c in tests.evaluate(pool)}
    assert out["max_single_obligor"].value == pytest.approx(0.02)
    assert out["top_obligor_exception"].value == pytest.approx(0.03)
    # Ind0..Ind4 hold ten 1m loans each (10%); Media holds 5m
    assert out["max_largest_industry"].value == pytest.approx(0.10)
    assert all(c.passed for c in out.values())
    big = make_loan("NEW", 15e6, industry="Media")  # Media 20m / 115m = 17.4%
    pro_forma = {c.name: c for c in tests.evaluate_with_purchase(pool, big)}
    assert pro_forma["max_largest_industry"].passed is False
    assert pro_forma["max_single_obligor"].passed is False


def test_eligibility_and_quality() -> None:
    loan = make_loan(maturity=date(2040, 1, 1))
    elig = EligibilityTests(
        EligibilityCriteria(max_maturity=date(2037, 1, 23), allowed_liens=frozenset({"first_lien"}))
    )
    results = {c.name: c.passed for c in elig.evaluate(loan, date(2025, 1, 1))}
    assert results["maturity_before_limit"] is False and results["permitted_lien"] is True
    assert not elig.is_eligible(loan, date(2025, 1, 1))
    metrics = PortfolioMetrics(CollateralPool([make_loan("A", 1e6, 400)]))
    q = CollateralQualityTests({"min_was": 0.035, "max_warf": 2500})
    out = {c.name: c for c in q.evaluate(metrics)}
    assert out["min_was"].passed is True and out["max_warf"].passed is False
    with pytest.raises(ValueError):
        CollateralQualityTests({"unknown": 1.0})
