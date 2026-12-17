"""Independent financial benchmarks — expected values derived by hand.

Each test states its hand calculation in the docstring; the expected numbers
are literals (or arithmetic written out in the test), never produced by the
method under test. SYNTHETIC inputs only.
"""

from __future__ import annotations

import math
from datetime import date

import pytest
from tests.conftest import make_loan, make_scenario, make_state, make_tiny_terms

from clo_modeler.collateral import CollateralPool
from clo_modeler.compliance import PortfolioMetrics
from clo_modeler.coverage import CoverageCalculator, CoverageInputs
from clo_modeler.engine import CLOEngine
from clo_modeler.lifecycle import ReinvestmentManager
from clo_modeler.waterfall import (
    EnforcementWaterfall,
    InterestWaterfall,
    PrincipalWaterfall,
    WaterfallContext,
)

pytestmark = pytest.mark.financial

Q1 = (date(2025, 1, 1), date(2025, 4, 1))  # 90 days


# ------------------------------------------------------------ 1. one loan
def test_benchmark_single_loan_interest() -> None:
    """1,000,000 x (max(3.00%, 1.00%) + 3.50%) x 90/360 = 16,250.00;
    with SOFR 0.50% the 1.00% floor binds: 1,000,000 x 4.50% x 0.25 = 11,250.00."""
    loan = make_loan()
    assert loan.accrue_interest(*Q1, 0.03) == pytest.approx(16_250.00, abs=1e-6)
    assert loan.accrue_interest(*Q1, 0.005) == pytest.approx(11_250.00, abs=1e-6)


# ------------------------------------------- 2. performing + defaulted loan
def test_benchmark_performing_and_defaulted_loan() -> None:
    """Loan 2 defaults at the start of the quarter, 60% recovery, zero lag:
    recovery cash 600,000, realized loss 400,000, interest only on loan 1 (16,250)."""
    pool = CollateralPool([make_loan("L1"), make_loan("L2")])
    pool.get("L2").apply_default(date(2025, 1, 1), recovery_rate=0.6, recovery_lag_months=0)
    flows = pool.aggregate_cashflows(*Q1, make_scenario(), 1, reference_rate=0.03)
    assert flows["interest"] == pytest.approx(16_250.0)
    assert flows["recovery"] == pytest.approx(600_000.0)
    assert flows["realized_loss"] == pytest.approx(400_000.0)
    assert pool.defaulted_balance() == pytest.approx(0.0)


def test_benchmark_loan_quarter_with_cdr_and_cpr() -> None:
    """Par 1,000,000; CDR 10%, CPR 20%; 90-day period, t = 90/365.
    MDR = 1 - 0.9^t = 0.025645; default = 25,645.4.
    Interest on survivors = 974,354.6 x 6.5% x 0.25 = 15,833.26.
    SMM = 1 - 0.8^t = 0.053535; prepayment = 974,354.6 x 0.053535 = 52,162."""
    t = 90 / 365
    mdr = 1 - 0.9**t
    smm = 1 - 0.8**t
    assert mdr == pytest.approx(0.025645, abs=1e-6)
    assert smm == pytest.approx(0.053535, abs=1e-6)
    loan = make_loan()
    flows = loan.project_period(*Q1, make_scenario(cdr=0.10, cpr=0.20, recovery_lag_months=12), 1)
    survivors = 1_000_000 * (1 - mdr)
    assert flows["default"] == pytest.approx(1_000_000 * mdr, rel=1e-12)
    assert flows["interest"] == pytest.approx(survivors * 0.065 * 0.25, rel=1e-12)
    assert flows["prepayment"] == pytest.approx(survivors * smm, rel=1e-12)
    assert flows["ending_par"] == pytest.approx(survivors * (1 - smm), rel=1e-12)
    # par conservation: beginning = defaults + scheduled + prepayment + ending
    assert flows["beginning_par"] == pytest.approx(
        flows["default"] + flows["scheduled_principal"] + flows["prepayment"] + flows["ending_par"]
    )


# ---------------------------------------------------- 3. small portfolio
def test_benchmark_small_portfolio_metrics() -> None:
    """Par 100/200/300m, spreads 300/400/500 bp, ratings B+/B/B-, RR 50/40/30%:
    WAS = 2,600/600 = 4.3333%; WARF = 1,813,000/600 = 3,021.67;
    WARR = 220/600 = 36.667%; bullet WAL from 2025-01-01 with maturities of
    730, 1,461 and 2,191 days = 1,022,500 / 219,000 = 4.66895 years."""
    pool = CollateralPool(
        [
            make_loan("A", 100e6, 300, rating="B+", recovery=0.5, maturity=date(2027, 1, 1)),
            make_loan("B", 200e6, 400, rating="B", recovery=0.4, maturity=date(2029, 1, 1)),
            make_loan("C", 300e6, 500, rating="B-", recovery=0.3, maturity=date(2031, 1, 1)),
        ]
    )
    m = PortfolioMetrics(pool)
    assert m.calculate_was() == pytest.approx(2600 / 600 / 100)
    assert m.calculate_warf() == pytest.approx(1_813_000 / 600)
    assert m.calculate_warr() == pytest.approx(220 / 600)
    assert m.calculate_wal(date(2025, 1, 1)) == pytest.approx(1_022_500 / 219_000)


# ------------------------------------------ 4. two-tranche interest waterfall
def _context(terms, failing=frozenset(), inputs=None, **kw):  # type: ignore[no-untyped-def]
    calc = CoverageCalculator(terms.oc_tests, terms.ic_tests, terms.note_payment_sequence)
    return WaterfallContext(
        period=1,
        note_payment_sequence=terms.note_payment_sequence,
        coverage=calc,
        coverage_inputs=inputs or CoverageInputs(100e6, 10e6, 0.0, {}),
        failing_groups=set(failing),
        fee_due={
            "taxes": 0.0,
            "admin_capped": 0.0,
            "senior_management_fee": 0.0,
            "admin_excess": 0.0,
        },
        **kw,
    )


def _accrue(state, terms, rate=0.03):  # type: ignore[no-untyped-def]
    for t in state.capital_structure.secured:
        t.record_interest_due(t.accrue_interest(*Q1, rate))


def test_benchmark_two_tranche_interest_waterfall() -> None:
    """A: 80m x 4% x 0.25 = 800,000; B: 10m x 5% x 0.25 = 125,000.
    Interest Proceeds 1,000,000 -> residual 75,000; cash fully distributed."""
    terms = make_tiny_terms()
    state = make_state(terms, CollateralPool())
    _accrue(state, terms)
    res = InterestWaterfall().execute(1_000_000.0, state, terms, 1, _context(terms))
    assert res.interest_paid == pytest.approx({"A": 800_000.0, "B": 125_000.0})
    assert res.residual_paid == pytest.approx(75_000.0)
    assert res.remaining_cash == pytest.approx(0.0)
    assert sum(step["paid"] for step in res.trace) == pytest.approx(1_000_000.0)


def test_benchmark_interest_shortfall_and_deferral() -> None:
    """Only 850,000 available: A paid 800,000; B receives 50,000 and 75,000 is
    unpaid; B is deferrable so 75,000 becomes Deferred Interest (balance 10,075,000)."""
    terms = make_tiny_terms()
    state = make_state(terms, CollateralPool())
    _accrue(state, terms)
    InterestWaterfall().execute(850_000.0, state, terms, 1, _context(terms))
    b = state.capital_structure.get("B")
    assert b.state.interest_shortfall == pytest.approx(75_000.0)
    assert b.defer_interest() == pytest.approx(75_000.0)
    assert b.state.current_balance == pytest.approx(10_075_000.0)


# ----------------------------------------------------- 5./6. OC pass / fail
def test_benchmark_passing_oc() -> None:
    """Adjusted par 100m: A OC = 100/80 = 125% >= 120%; A/B OC = 100/90 = 111.1% >= 110%."""
    terms = make_tiny_terms()
    state = make_state(terms, CollateralPool())
    calc = CoverageCalculator(terms.oc_tests, (), terms.note_payment_sequence)
    out = {
        c.name: c
        for c in calc.evaluate(state.capital_structure, CoverageInputs(100e6, 0, 0, {}), 1)
    }
    assert out["Class A OC"].value == pytest.approx(1.25)
    assert out["Class A/B OC"].value == pytest.approx(100 / 90)
    assert all(c.passed for c in out.values())


def test_benchmark_failing_oc_and_cure_amounts() -> None:
    """Adjusted par 92m: A OC = 115% < 120%.
    Interest-funded cure: 80 - 92/1.2 = 3,333,333.33.
    Principal-cash-funded cure: (1.2 x 80 - 92)/(1.2 - 1) = 20,000,000.
    A/B group after the A cure: denominator 86.667m -> 92/86.667 = 106.2% < 110%;
    required D <= 92/1.1 = 83.636m, i.e. total A/B cure 90 - 83.636 = 6,363,636.36."""
    terms = make_tiny_terms()
    state = make_state(terms, CollateralPool())
    calc = CoverageCalculator(terms.oc_tests, (), terms.note_payment_sequence)
    inputs = CoverageInputs(92e6, 0, 0, {})
    out = {c.name: c for c in calc.evaluate(state.capital_structure, inputs, 1)}
    assert out["Class A OC"].passed is False
    assert out["Class A OC"].value == pytest.approx(1.15)
    assert terms.oc_tests[0].cure_amount(92e6, 80e6) == pytest.approx(80e6 - 92e6 / 1.2)
    assert terms.oc_tests[0].cure_amount(92e6, 80e6, numerator_reduces=True) == pytest.approx(20e6)
    cs = state.capital_structure
    assert calc.cure_amount(cs, inputs, "A", 1, 50e6) == pytest.approx(3_333_333.33, abs=0.02)
    assert calc.cure_amount(cs, inputs, "AB", 1, 50e6) == pytest.approx(90e6 - 92e6 / 1.1, abs=0.02)
    assert calc.cure_amount(cs, inputs, "A", 1, 50e6, numerator_reduces=True) == pytest.approx(
        20e6, abs=0.02
    )


# ------------------------------------------------- 7. interest diversion
def test_benchmark_interest_diversion_event() -> None:
    """Interest Proceeds 10,000,000, adjusted par 92m, both groups failing.
    Pay A interest 800,000; divert 3,333,333.33 to A principal (A cure); pay B
    interest 125,000; A/B cure needs 6,363,636.36 in total, of which
    3,333,333.33 is already paid -> 3,030,303.03 more; residual =
    10,000,000 - 800,000 - 3,333,333.33 - 125,000 - 3,030,303.03 = 2,711,363.64."""
    terms = make_tiny_terms()
    state = make_state(terms, CollateralPool())
    _accrue(state, terms)
    ctx = _context(terms, failing={"A", "AB"}, inputs=CoverageInputs(92e6, 10e6, 0, {}))
    res = InterestWaterfall().execute(10_000_000.0, state, terms, 1, ctx)
    assert res.cure_paid["A"] == pytest.approx(3_333_333.33, abs=0.02)
    assert res.cure_paid["AB"] == pytest.approx(3_030_303.03, abs=0.03)
    assert res.principal_paid["A"] == pytest.approx(6_363_636.36, abs=0.03)
    assert res.residual_paid == pytest.approx(2_711_363.64, abs=0.05)
    a = state.capital_structure.get("A").state.current_balance
    assert 92e6 / (a + 10e6) == pytest.approx(1.10, abs=1e-6)


# --------------------------------------------------- 8. principal waterfall
def test_benchmark_principal_waterfall_after_reinvestment_period() -> None:
    """After the RP, A balance 15m (already reduced), principal proceeds 20m:
    Note Payment Sequence pays A 15m, B interest/deferred 0, B principal 5m."""
    terms = make_tiny_terms()
    state = make_state(terms, CollateralPool())
    state.capital_structure.get("A").pay_principal(65e6)
    res = PrincipalWaterfall().execute(20e6, state, terms, 3, None, _context(terms))
    assert res.principal_paid == pytest.approx({"A": 15e6, "B": 5e6})
    assert res.residual_paid == pytest.approx(0.0)
    assert state.capital_structure.get("B").state.current_balance == pytest.approx(5e6)


# ------------------------------------------------------- 9. reinvestment
def test_benchmark_reinvestment_event() -> None:
    """During the RP, 10,000,000 of principal is released for reinvestment and
    bought at 99.0: par purchased = 10,000,000 / 0.99 = 10,101,010.10."""
    terms = make_tiny_terms()
    state = make_state(terms, CollateralPool([make_loan("L1", 90e6)]))
    res = PrincipalWaterfall().execute(
        10e6, state, terms, 1, None, _context(terms, in_reinvestment_period=True)
    )
    assert res.reinvestment_cash == pytest.approx(10e6)
    manager = ReinvestmentManager(terms, lot_fraction=1.0)
    spent = manager.reinvest(10e6, state, make_scenario(reinvestment_price=0.99), date(2025, 4, 1))
    assert spent == pytest.approx(10e6)
    assert state.pool.calculate_par_balance() - 90e6 == pytest.approx(10e6 / 0.99)


# ---------------------------------------------- 10. enforcement/termination
def test_benchmark_enforcement_waterfall() -> None:
    """Accelerated: 50,000,000 available, A interest due 800,000 ->
    A interest 800,000, A principal 49,200,000, nothing to B or the SUB."""
    terms = make_tiny_terms()
    state = make_state(terms, CollateralPool())
    _accrue(state, terms)
    res = EnforcementWaterfall().execute(50e6, state, terms, 1, _context(terms))
    assert res.interest_paid == pytest.approx({"A": 800_000.0})
    assert res.principal_paid == pytest.approx({"A": 49_200_000.0})
    assert res.residual_paid == 0.0


def test_benchmark_full_life_to_stated_maturity() -> None:
    """No credit events, collateral 100m at SOFR+350 bp (floor 1%) maturing on
    2026-12-01 (before the notes): the deal runs 8 quarters to 2027-01-01, the collateral is sold at par,
    notes are repaid in full, and the subordinated notes receive everything else."""
    terms = make_tiny_terms()
    pool = CollateralPool(
        [make_loan(f"L{i}", 10e6, obligor=f"O{i}", maturity=date(2026, 12, 1)) for i in range(10)]
    )
    result = CLOEngine.from_terms(terms).run(make_state(terms, pool), terms, make_scenario())
    assert result.n_periods == 8
    assert result.periods[-1].payment_date == date(2027, 1, 1)
    assert result.metadata["final_state"].terminated
    assert all(
        v == pytest.approx(0.0)
        for k, v in result.periods[-1].tranche_balances.items()
        if k != "SUB"
    )
    assert result.validation_passed()
    # Period 1 hand check: collateral interest 100m x 6.5% x 90/360 = 1,625,000;
    # note interest 800,000 + 125,000; residual 700,000.
    p1 = result.periods[0]
    assert p1.interest_proceeds["collateral_interest"] == pytest.approx(1_625_000.0)
    assert p1.subordinated_distributions == pytest.approx(700_000.0)
    assert math.isclose(p1.total_sources(), p1.total_uses(), abs_tol=0.01)
