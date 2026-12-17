"""Analytics (WAL/IRR/DM), validation, reconciliation, snapshots and the loader."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from tests.conftest import make_loan, make_scenario, make_state, make_tiny_terms

from clo_modeler.analytics import TrancheAnalytics
from clo_modeler.collateral import CollateralPool
from clo_modeler.core import PeriodCashflows, SimulationResult, VerificationStatus
from clo_modeler.data import CollateralDataLoader, TransactionSnapshot
from clo_modeler.engine import CLOEngine
from clo_modeler.exceptions import ConfigurationError, DataExtractionError, StateIntegrityError
from clo_modeler.validation import FinancialValidator, ReconciliationEngine

pytestmark = pytest.mark.financial


def _bond_result() -> SimulationResult:
    """Annual 5% bond: 100 par, coupons 5 at t=1,2 and 105 at t=3 (365-day years)."""
    dates = [date(2026, 1, 1), date(2027, 1, 1), date(2028, 1, 1)]  # 365, 365, 365 days
    periods = []
    for i, d in enumerate(dates, start=1):
        periods.append(
            PeriodCashflows(
                period=i,
                payment_date=d,
                reference_rate=0.03,
                accrual_start=date(2025 + i - 1, 1, 1),
                tranche_interest_paid={"X": 5.0},
                tranche_principal_paid={"X": 100.0 if i == 3 else 0.0},
                tranche_balances={"X": 0.0 if i == 3 else 100.0},
            )
        )
    return SimulationResult(
        "bond",
        "s",
        periods,
        tranche_ids=("X",),
        original_balances={"X": 100.0},
        closing_date=date(2025, 1, 1),
    )


def test_irr_pv_wal_on_known_bond() -> None:
    """At par the annual-compounding IRR of a 5% annual bond is exactly 5%;
    PV at 5% = 100; WAL = 3 years (single bullet); modified duration =
    Macaulay / 1.05 = 2.8594 / 1.05 = 2.7232."""
    a = TrancheAnalytics(_bond_result(), "X")
    assert a.irr(1.0).value == pytest.approx(0.05, abs=1e-10)
    assert a.present_value(0.05) == pytest.approx(100.0)
    assert a.weighted_average_life() == pytest.approx(3.0)
    macaulay = (5 / 1.05 + 2 * 5 / 1.05**2 + 3 * 105 / 1.05**3) / 100
    assert a.modified_duration() == pytest.approx(macaulay / 1.05, rel=1e-6)
    assert a.irr(0.95).value > 0.05  # discount price -> higher yield
    assert a.principal_loss() == 0.0
    assert a.redemption_date() == date(2028, 1, 1)


def test_irr_reports_absence_of_solution() -> None:
    res = _bond_result()
    for p in res.periods:
        p.tranche_interest_paid = {"X": 0.0}
        p.tranche_principal_paid = {"X": 0.0}
    out = TrancheAnalytics(res, "X").irr(1.0)
    assert not out.converged and out.reason


def test_discount_margin_equals_spread_at_par_without_losses() -> None:
    """A floating note paying Benchmark + 100 bp on ACT/360 with no losses is worth par
    when discounted at Benchmark + 100 bp -> DM at par = 0.0100."""
    terms = make_tiny_terms()
    pool = CollateralPool([make_loan(f"L{i}", 10e6, maturity=date(2026, 12, 1)) for i in range(10)])
    result = CLOEngine.from_terms(terms).run(make_state(terms, pool), terms, make_scenario())
    assert TrancheAnalytics(result, "A").discount_margin(1.0).value == pytest.approx(
        0.0100, abs=1e-8
    )
    assert TrancheAnalytics(result, "B").discount_margin(1.0).value == pytest.approx(
        0.0200, abs=1e-8
    )


def test_validator_detects_broken_identity() -> None:
    p = PeriodCashflows(period=1, interest_proceeds={"i": 100.0}, subordinated_distributions=99.0)
    check = FinancialValidator().check_cash_conservation(p)
    assert check.passed is False and check.value == pytest.approx(1.0)
    with pytest.raises(Exception, match="sources"):
        FinancialValidator.raise_on_failure([check])


def test_reconciliation_engine() -> None:
    model = pd.DataFrame(
        {"period": [1, 1, 2], "item": ["A", "B", "A"], "value": [100.0, 50.0, 90.0]}
    )
    ref = pd.DataFrame({"period": [1, 1, 2], "item": ["A", "B", "A"], "value": [100.0, 50.5, 90.0]})
    cmp = ReconciliationEngine(abs_tolerance=0.1).compare(model, ref)
    first = ReconciliationEngine().identify_first_difference(cmp)
    assert first is not None and first["item"] == "B" and first["period"] == 1
    assert int(cmp["breach"].sum()) == 1


def test_snapshot_roundtrip_diff_and_apply(tmp_path: Path) -> None:
    terms = make_tiny_terms()
    pool = CollateralPool([make_loan("L1", 50e6), make_loan("L2", 50e6)])
    engine = CLOEngine.from_terms(terms)
    state1, _ = engine.step(make_state(terms, pool), terms, make_scenario(cpr=0.2))
    snap = TransactionSnapshot.from_state("tiny", state1)
    path = snap.save(tmp_path)
    loaded = TransactionSnapshot.load(path)
    assert loaded.content_hash == snap.compute_hash()
    # an "illustrative trustee report": L2 repaid, A note balance reduced
    payload = dict(loaded.payload)
    payload["loans"] = {k: dict(v) for k, v in payload["loans"].items() if k != "L2"}
    payload["tranches"] = {k: dict(v) for k, v in payload["tranches"].items()}
    payload["tranches"]["A"]["current_balance"] = 70e6
    report = TransactionSnapshot(
        "tiny", loaded.as_of_date, ["ILLUSTRATIVE"], "synthetic", payload=payload
    )
    delta = loaded.diff(report)
    assert delta["loans_removed"] == ["L2"]
    assert any(c[0] == "tranches.A.current_balance" and c[2] == 70e6 for c in delta["changes"])
    updated = report.apply_to_state(state1)
    assert (
        "L2" not in updated.pool
        and updated.capital_structure.get("A").state.current_balance == 70e6
    )
    assert (
        state1.capital_structure.get("A").state.current_balance == 80e6
    )  # original untouched (no cure: OC passes)
    next_state, _ = engine.step(updated, terms, make_scenario())  # projection continues
    assert next_state.period == 2
    record = json.loads(path.read_text(encoding="utf-8"))
    record["payload"]["tranches"]["A"]["current_balance"] = 1.0  # tamper without re-hashing
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ConfigurationError):
        TransactionSnapshot.load(path)
    bad = dict(payload)
    bad["loans"] = {"UNKNOWN": {"current_par": 1.0}}
    with pytest.raises(StateIntegrityError):
        TransactionSnapshot("tiny", loaded.as_of_date, payload=bad).apply_to_state(state1)


def test_collateral_loader(tmp_path: Path, repo_root: Path) -> None:
    pool = CollateralDataLoader(
        repo_root / "data/synthetic/mfic_synthetic_portfolio.csv", VerificationStatus.SYNTHETIC
    ).load()
    assert pool.calculate_par_balance() == pytest.approx(525_000_000)
    assert all(loan.terms.data_status is VerificationStatus.SYNTHETIC for loan in pool)
    with pytest.raises(DataExtractionError, match="synthetic"):
        CollateralDataLoader(
            repo_root / "data/synthetic/mfic_synthetic_portfolio.csv", VerificationStatus.VERIFIED
        ).load()
    bad = tmp_path / "bad.csv"
    pd.DataFrame(
        {
            "loan_id": ["a", "a"],
            "obligor": ["x", "y"],
            "rate_type": ["floating"] * 2,
            "maturity_date": ["2030-01-01"] * 2,
            "original_par": [1.0, 1.0],
            "current_par": [2.0, 1.0],
            "day_count": ["ACT/360"] * 2,
        }
    ).to_csv(bad, index=False)
    issues = CollateralDataLoader(bad, VerificationStatus.SYNTHETIC).validate(
        CollateralDataLoader(bad, VerificationStatus.SYNTHETIC).read()
    )
    assert any("duplicate" in i for i in issues)
    assert any("exceeds original_par" in i for i in issues)
    assert any("without spread_bps" in i for i in issues)
