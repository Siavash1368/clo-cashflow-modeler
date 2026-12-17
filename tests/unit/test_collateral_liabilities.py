"""Financial: loans, pool, tranches, accounts and the Note Payment Sequence."""

from __future__ import annotations

from datetime import date

import pytest
from tests.conftest import make_loan, make_scenario

from clo_modeler.collateral import CollateralPool, Loan, LoanState, LoanTerms
from clo_modeler.core import DayCountConvention, RateType
from clo_modeler.exceptions import StateIntegrityError, UnverifiedTermError
from clo_modeler.liabilities import (
    CapitalStructure,
    Tranche,
    TrancheState,
    TrancheTerms,
    TransactionAccounts,
    apply_note_payment_sequence,
)

pytestmark = pytest.mark.financial
Q1 = (date(2025, 1, 1), date(2025, 4, 1))


def test_fixed_rate_loan_30_360() -> None:
    """2,000,000 x 8% x 90/360 (30/360, Jan 1 -> Apr 1) = 40,000."""
    loan = Loan(
        LoanTerms(
            "F",
            "F",
            2e6,
            date(2030, 1, 1),
            rate_type=RateType.FIXED,
            fixed_coupon=0.08,
            day_count=DayCountConvention.THIRTY_360,
        )
    )
    assert loan.coupon_rate(0.10) == 0.08
    assert loan.accrue_interest(*Q1, 0.10) == pytest.approx(40_000.0)


def test_missing_terms_raise() -> None:
    loan = Loan(LoanTerms("X", "X", 1.0, date(2030, 1, 1), spread_bps=100.0))
    with pytest.raises(UnverifiedTermError):
        loan.accrue_interest(*Q1, 0.03)  # day count missing
    with pytest.raises(UnverifiedTermError):
        Loan(LoanTerms("Y", "Y", 1.0, date(2030, 1, 1))).coupon_rate(0.03)


def test_scheduled_amortization_scales_with_prepayments() -> None:
    """Instalments of 25,000 per quarter on 1,000,000 original par; after a 50%
    prepayment the next instalment scales to 25,000 x 500,000/1,000,000 = 12,500."""
    terms = LoanTerms(
        "A",
        "A",
        1e6,
        date(2027, 1, 1),
        spread_bps=300,
        day_count=DayCountConvention.ACT_360,
        amortization=((date(2025, 3, 31), 25_000.0), (date(2025, 6, 30), 25_000.0)),
    )
    loan = Loan(terms)
    assert loan.calculate_scheduled_principal(*Q1) == pytest.approx(25_000.0)
    loan.apply_scheduled_principal(25_000.0)
    loan.apply_prepayment(487_500.0)
    assert loan.state.current_par == pytest.approx(487_500.0)
    # scheduled balance before 2nd instalment = 975,000 -> 25,000 x 487,500/975,000
    assert loan.calculate_scheduled_principal(date(2025, 4, 1), date(2025, 7, 1)) == pytest.approx(
        12_500.0
    )
    assert loan.calculate_scheduled_principal(date(2026, 10, 1), date(2027, 2, 1)) == pytest.approx(
        487_500.0
    )


def test_prepayment_capped_and_default_partial() -> None:
    loan = make_loan()
    assert loan.apply_prepayment(5e6) == pytest.approx(1e6)
    assert loan.state.current_par == 0.0
    loan2 = make_loan("L2")
    assert (
        loan2.apply_default(date(2025, 1, 1), 250_000, recovery_rate=0.4, recovery_lag_months=6)
        == 250_000
    )
    assert loan2.state.current_par == 750_000 and not loan2.state.is_defaulted
    assert loan2.state.pending_recoveries[0].receipt_date == date(2025, 7, 1)
    cash, loss = loan2.process_recoveries(date(2025, 7, 1))
    assert (cash, loss) == (0.0, 0.0)  # receipt date not before end
    cash, loss = loan2.process_recoveries(date(2025, 7, 2))
    assert cash == pytest.approx(100_000) and loss == pytest.approx(150_000)
    assert loan2.state.defaulted_par == 0.0


def test_recovery_lag_delays_cash() -> None:
    pool = CollateralPool([make_loan()])
    sc = make_scenario(cdr=1.0, recovery_lag_months=6)
    first = pool.aggregate_cashflows(*Q1, sc, 1)
    assert first["default"] == pytest.approx(1e6) and first["recovery"] == 0.0
    second = pool.aggregate_cashflows(date(2025, 4, 1), date(2025, 7, 1), sc, 2)
    assert second["recovery"] == 0.0
    third = pool.aggregate_cashflows(date(2025, 7, 1), date(2025, 10, 1), sc, 3)
    assert third["recovery"] == pytest.approx(600_000) and third["realized_loss"] == pytest.approx(
        400_000
    )


def test_stochastic_defaults_are_reproducible() -> None:
    def run(seed: int) -> float:
        pool = CollateralPool([make_loan(f"L{i}") for i in range(200)])
        sc = make_scenario(cdr=0.3, default_mode="stochastic", seed=seed)
        return pool.aggregate_cashflows(*Q1, sc, 1)["default"]

    assert run(7) == run(7)
    assert run(7) != run(8)
    assert run(7) % 1e6 == pytest.approx(0.0)  # whole-loan defaults


def test_pool_copy_is_independent() -> None:
    pool = CollateralPool([make_loan()])
    clone = pool.copy()
    clone.get("L1").apply_prepayment(1.0)
    assert pool.get("L1").state.current_par == 1e6


def test_tranche_interest_deferral_and_principal() -> None:
    """10m at 5% x 0.25 = 125,000 due; 100,000 paid; 25,000 deferred and capitalised;
    next period interest accrues on 10,025,000; principal capped at principal balance."""
    t = Tranche(
        TrancheTerms(
            "B",
            2,
            10e6,
            spread_bps=200,
            day_count=DayCountConvention.ACT_360,
            is_deferrable=True,
            reference_rate_floor=0.0,
        )
    )
    due = t.accrue_interest(*Q1, 0.03)
    assert due == pytest.approx(125_000)
    t.record_interest_due(due)
    assert t.pay_interest(100_000) == pytest.approx(100_000)
    assert t.defer_interest() == pytest.approx(25_000)
    assert t.state.current_balance == pytest.approx(10_025_000)
    assert t.accrue_interest(*Q1, 0.03) == pytest.approx(10_025_000 * 0.05 * 0.25)
    assert t.pay_principal(20e6) == pytest.approx(10e6)
    assert t.state.current_balance == pytest.approx(25_000)
    assert t.pay_deferred_interest(1e6) == pytest.approx(25_000)
    assert t.state.current_balance == 0.0


def test_non_deferrable_cannot_defer_and_floor_applies() -> None:
    t = Tranche(
        TrancheTerms(
            "A",
            1,
            1e6,
            spread_bps=100,
            day_count=DayCountConvention.ACT_360,
            is_deferrable=False,
            reference_rate_floor=0.0,
        )
    )
    assert t.interest_rate(-0.01) == pytest.approx(0.01)
    t.record_interest_due(10.0)
    with pytest.raises(UnverifiedTermError):
        t.defer_interest()


def test_unpaid_interest_accrues_interest() -> None:
    t = Tranche(
        TrancheTerms(
            "A", 1, 1e6, spread_bps=100, day_count=DayCountConvention.ACT_360, is_deferrable=False
        ),
        TrancheState(1e6, interest_shortfall=1000.0),
    )
    assert t.accrue_interest(*Q1, 0.03) == pytest.approx(1_001_000 * 0.04 * 0.25)


def test_accounts_never_overdrawn() -> None:
    acc = TransactionAccounts()
    acc.deposit("interest_collection", 100.0)
    assert acc.transfer("interest_collection", "principal_collection", 40.0) == 40.0
    assert acc.total() == pytest.approx(100.0)
    with pytest.raises(StateIntegrityError):
        acc.withdraw("interest_collection", 61.0)
    with pytest.raises(KeyError):
        acc.deposit("unknown", 1.0)


def test_note_payment_sequence_and_controlling_class() -> None:
    a = Tranche(TrancheTerms("A", 1, 50.0), TrancheState(50.0))
    b = Tranche(
        TrancheTerms("B", 2, 20.0, is_deferrable=True),
        TrancheState(25.0, interest_shortfall=2.0, deferred_interest=5.0),
    )
    cs = CapitalStructure([a, b])
    unused, payments = apply_note_payment_sequence(
        cs, (("principal", "A"), ("interest", "B"), ("deferred", "B"), ("principal", "B")), 60.0
    )
    assert payments == [
        ("principal", "A", 50.0),
        ("interest", "B", 2.0),
        ("deferred", "B", 5.0),
        ("principal", "B", 3.0),
    ]
    assert unused == 0.0
    assert cs.controlling_class() == "B"
    assert cs.outstanding_balance(classes=["A", "B"]) == pytest.approx(17.0)


def test_loan_state_validation() -> None:
    with pytest.raises(ValueError):
        LoanState(current_par=-1.0)
    with pytest.raises(ValueError):
        LoanTerms("A", "A", 1.0, date(2030, 1, 1), amortization=((date(2026, 1, 1), 2.0),))
