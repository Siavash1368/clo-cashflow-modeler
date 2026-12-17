"""Integration: full MFIC and illustrative runs from configuration files."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from clo_modeler.analytics import MonteCarloRunner, ScenarioRunner
from clo_modeler.core import DealTerms
from clo_modeler.data.config import load_deal_config
from clo_modeler.engine import SimulationRunner
from clo_modeler.validation import ContractualValidator
from clo_modeler.validation.reconciliation import PUBLIC_BALANCE_REFERENCES

pytestmark = pytest.mark.integration
SCEN = Path("configs/scenarios")


@pytest.fixture(scope="module")
def mfic_base(repo_root: Path):  # type: ignore[no-untyped-def]
    runner = SimulationRunner(
        repo_root / "configs/deals/mfic_bethesda_clo_2.yaml", repo_root / SCEN / "base.yaml"
    )
    return runner, runner.run()


def test_mfic_base_runs_and_conserves_cash(mfic_base) -> None:  # type: ignore[no-untyped-def]
    _, result = mfic_base
    assert result.n_periods > 30
    assert result.validation_passed()
    assert result.metadata["collateral_provenance"] == "synthetic"
    assert result.metadata["final_state"].terminated


@pytest.mark.financial
def test_mfic_first_period_note_interest_hand_check(mfic_base) -> None:  # type: ignore[no-untyped-def]
    """Interest Accrual Period 2025-02-24 -> 2025-07-23 = 149 days, ACT/360,
    Term SOFR 3.75%: A-1 = 304.5m x 5.23% = 15,925,350 p.a.; x 149/360 = 6,591,325.42, etc."""
    _, result = mfic_base
    dcf = 149 / 360
    expected = {
        "A-1": 304.5e6 * (0.0375 + 0.0148) * dcf,
        "A-2": 21.0e6 * (0.0375 + 0.0170) * dcf,
        "B": 31.5e6 * (0.0375 + 0.0185) * dcf,
        "C": 42.0e6 * (0.0375 + 0.0230) * dcf,
        "D": 31.5e6 * (0.0375 + 0.0375) * dcf,
    }
    p1 = result.periods[0]
    assert p1.payment_date == date(2025, 7, 23)
    assert p1.collection_end == date(2025, 7, 9)  # tenth Business Day before
    for tid, value in expected.items():
        assert p1.tranche_interest_paid[tid] == pytest.approx(value, rel=1e-12)
    assert expected["A-1"] == pytest.approx(6_591_325.42, abs=0.01)


def test_mfic_lifecycle_reinvestment_then_amortization(mfic_base) -> None:  # type: ignore[no-untyped-def]
    _, result = mfic_base
    by_date = {p.payment_date: p for p in result.periods}
    assert by_date[date(2029, 4, 23)].lifecycle == "reinvestment"  # inclusive end, §1.1
    assert by_date[date(2029, 7, 23)].lifecycle == "amortization"
    assert all(
        p.tranche_principal_paid.get("A-1", 0) == 0
        for p in result.periods
        if p.payment_date <= date(2029, 4, 23)
    )


def test_public_balance_reference(mfic_base) -> None:  # type: ignore[no-untyped-def]
    """Sponsor filings report A-1..C outstanding of $399.0m at 2025-12-31 and
    2026-09-30. During the Reinvestment Period with passing coverage tests the
    model also pays no principal, so the balances agree — a weak but genuine check."""
    _, result = mfic_base
    for ref in PUBLIC_BALANCE_REFERENCES:
        last = [p for p in result.periods if p.payment_date <= ref["as_of"]][-1]
        total = sum(last.tranche_balances[c] for c in ref["classes"])
        assert total == pytest.approx(ref["principal_outstanding"])


def test_step_does_not_mutate_input(mfic_base) -> None:  # type: ignore[no-untyped-def]
    runner, _ = mfic_base
    state = runner.initial_state
    par = state.pool.calculate_par_balance()
    runner.engine.step(state, runner.terms, runner.scenario)
    assert state.pool.calculate_par_balance() == par and state.period == 0


@pytest.mark.financial
def test_scenario_independence_and_stress_behaviour(repo_root: Path) -> None:
    deal = repo_root / "configs/deals/mfic_bethesda_clo_2.yaml"
    both = ScenarioRunner(
        deal, [repo_root / SCEN / "severe_combined.yaml", repo_root / SCEN / "base.yaml"]
    ).run_all()
    alone = ScenarioRunner(deal, [repo_root / SCEN / "base.yaml"]).run_all()
    assert both["base"].to_frame().equals(alone["base"].to_frame())
    severe = both["severe_combined"]
    frame = severe.to_frame()
    assert frame["diverted_interest"].sum() > 0
    assert sum(sum(p.tranche_interest_deferred.values()) for p in severe.periods) > 0
    assert severe.validation_passed()
    terms = DealTerms.from_config(load_deal_config(deal))
    checks = ContractualValidator().check_simulation_behaviour(severe, terms)
    assert all(c.passed for c in checks), [c for c in checks if not c.passed]


def test_lifecycle_scenarios(repo_root: Path) -> None:
    deal = repo_root / "configs/deals/mfic_bethesda_clo_2.yaml"
    res = ScenarioRunner(
        deal, [repo_root / SCEN / "early_rp_end.yaml", repo_root / SCEN / "optional_call.yaml"]
    ).run_all()
    early = res["early_rp_end"]
    first_paydown = next(
        p.payment_date for p in early.periods if p.tranche_principal_paid.get("A-1")
    )
    assert first_paydown == date(2026, 10, 23)
    call = res["optional_call"]
    assert call.periods[-1].payment_date == date(2027, 4, 23)
    assert all(
        v == pytest.approx(0.0) for k, v in call.periods[-1].tranche_balances.items() if k != "SUB"
    )


def test_illustrative_deal_end_to_end(repo_root: Path) -> None:
    result = SimulationRunner(
        repo_root / "configs/deals/illustrative_bsl_clo.yaml", repo_root / SCEN / "base.yaml"
    ).run()
    assert result.validation_passed()
    fees = sum(sum(p.fees_paid.values()) for p in result.periods)
    assert fees > 0  # senior + subordinated management fees modeled


def test_monte_carlo_reproducible(repo_root: Path) -> None:
    runner = SimulationRunner(
        repo_root / "configs/deals/mfic_bethesda_clo_2.yaml", repo_root / SCEN / "base.yaml"
    )
    runner.build()
    mc = MonteCarloRunner(runner.terms, runner.pool, runner.scenario)
    a = mc.run(n_paths=3, base_seed=11)
    b = mc.run(n_paths=3, base_seed=11)
    assert a.paths.equals(b.paths)
    assert set(a.summary().columns) >= {"mean", "std_error", "p05", "p95"}
