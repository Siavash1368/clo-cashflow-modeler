"""Infrastructure: unimplemented financial methods fail loudly, never return numbers.

This guards against a placeholder silently producing a misleading result. When a
method is implemented, remove it from ``PENDING`` and add real financial tests
(marked ``financial``) with independently computed expectations.
"""

from __future__ import annotations

import inspect
from datetime import date

import pytest

from clo_modeler.analytics import ReportGenerator, ScenarioRunner, TrancheAnalytics
from clo_modeler.collateral import CollateralCashflowEngine, CollateralPool, Loan, LoanTerms
from clo_modeler.compliance import (
    CollateralQualityTests,
    ConcentrationTests,
    EligibilityTests,
    PortfolioMetrics,
)
from clo_modeler.core import DealTerms, PeriodCashflows, ScenarioAssumptions, SimulationResult
from clo_modeler.coverage import CollateralAdjustments, ICTest, OCTest
from clo_modeler.engine import CLOEngine
from clo_modeler.exceptions import FinancialLogicNotImplementedError
from clo_modeler.liabilities import (
    CapitalStructure,
    Tranche,
    TrancheState,
    TrancheTerms,
    TransactionAccounts,
)
from clo_modeler.lifecycle import ReinvestmentManager
from clo_modeler.validation import FinancialValidator, ReconciliationEngine
from clo_modeler.waterfall import EnforcementWaterfall, InterestWaterfall, PrincipalWaterfall

pytestmark = pytest.mark.infrastructure

D0, D1 = date(2025, 4, 1), date(2025, 7, 1)
LOAN = Loan(LoanTerms("SYN", "Synthetic", 100.0, date(2030, 1, 1), spread_bps=300.0))
POOL = CollateralPool([LOAN])
TRANCHE = Tranche(TrancheTerms("SYN", 1), TrancheState(current_balance=100.0))
TERMS = DealTerms(deal_id="d", issuer_name="I")
SCEN = ScenarioAssumptions(name="s")
RESULT = SimulationResult(deal_id="d", scenario_name="s")

PENDING = {
    "DealTerms.from_config": lambda: DealTerms.from_config(None),  # type: ignore[arg-type]
    "Loan.coupon_rate": lambda: LOAN.coupon_rate(0.04),
    "Loan.accrue_interest": lambda: LOAN.accrue_interest(D0, D1, 0.04),
    "Loan.calculate_scheduled_principal": lambda: LOAN.calculate_scheduled_principal(D0, D1),
    "Loan.apply_prepayment": lambda: LOAN.apply_prepayment(1.0),
    "Loan.apply_default": lambda: LOAN.apply_default(D0),
    "Loan.receive_recovery": lambda: LOAN.receive_recovery(1.0),
    "CollateralPool.calculate_par_balance": lambda: POOL.calculate_par_balance(),
    "CollateralPool.aggregate_cashflows": lambda: POOL.aggregate_cashflows(D0, D1, SCEN, 1),
    "CollateralCashflowEngine.project_period": lambda: CollateralCashflowEngine().project_period(
        POOL, D0, D1, SCEN, 1
    ),
    "Tranche.accrue_interest": lambda: TRANCHE.accrue_interest(D0, D1, 0.04),
    "Tranche.pay_interest": lambda: TRANCHE.pay_interest(1.0),
    "Tranche.defer_interest": lambda: TRANCHE.defer_interest(1.0),
    "Tranche.pay_principal": lambda: TRANCHE.pay_principal(1.0),
    "CapitalStructure.outstanding_balance": lambda: CapitalStructure(
        [TRANCHE]
    ).outstanding_balance(),
    "TransactionAccounts.deposit": lambda: TransactionAccounts(["a"]).deposit("a", 1.0),
    "PortfolioMetrics.calculate_was": lambda: PortfolioMetrics(POOL).calculate_was(),
    "PortfolioMetrics.calculate_warf": lambda: PortfolioMetrics(POOL).calculate_warf(),
    "PortfolioMetrics.calculate_wal": lambda: PortfolioMetrics(POOL).calculate_wal(D0),
    "PortfolioMetrics.calculate_warr": lambda: PortfolioMetrics(POOL).calculate_warr(),
    "PortfolioMetrics.calculate_diversity": lambda: PortfolioMetrics(POOL).calculate_diversity(),
    "ConcentrationTests.evaluate": lambda: ConcentrationTests().evaluate(POOL),
    "EligibilityTests.evaluate": lambda: EligibilityTests().evaluate(LOAN, D0),
    "CollateralQualityTests.evaluate": lambda: CollateralQualityTests().evaluate(
        PortfolioMetrics(POOL)
    ),
    "CollateralAdjustments.calculate_ccc_adjustment": lambda: CollateralAdjustments(
        POOL
    ).calculate_ccc_adjustment(),
    "CollateralAdjustments.calculate_adjusted_par": lambda: CollateralAdjustments(
        POOL
    ).calculate_adjusted_par(0.0),
    "OCTest.calculate_ratio": lambda: OCTest("x", "SYN").calculate_ratio(1.0, 1.0),
    "OCTest.evaluate": lambda: OCTest("x", "SYN").evaluate(1.0, 1.0),
    "ICTest.calculate_ratio": lambda: ICTest("x", "SYN").calculate_ratio(1.0, 1.0),
    "ICTest.evaluate": lambda: ICTest("x", "SYN").evaluate(1.0, 1.0, 1),
    "InterestWaterfall.execute": lambda: InterestWaterfall().execute(1.0, None, TERMS, 1),  # type: ignore[arg-type]
    "PrincipalWaterfall.execute": lambda: PrincipalWaterfall().execute(1.0, None, TERMS, 1),  # type: ignore[arg-type]
    "EnforcementWaterfall.execute": lambda: EnforcementWaterfall().execute(1.0, None, TERMS, 1),  # type: ignore[arg-type]
    "ReinvestmentManager.is_reinvestment_period": lambda: ReinvestmentManager(
        TERMS
    ).is_reinvestment_period(D0, None),  # type: ignore[arg-type]
    "CLOEngine.step": lambda: CLOEngine(
        CollateralCashflowEngine(),
        InterestWaterfall(),
        PrincipalWaterfall(),
        EnforcementWaterfall(),
    ).step(None, TERMS, SCEN),  # type: ignore[arg-type]
    "PeriodCashflows.total_sources": lambda: PeriodCashflows(period=1).total_sources(),
    "FinancialValidator.check_cash_conservation": lambda: (
        FinancialValidator().check_cash_conservation(PeriodCashflows(period=1))
    ),
    "ReconciliationEngine.compare": lambda: ReconciliationEngine().compare(None, None),  # type: ignore[arg-type]
    "TrancheAnalytics.weighted_average_life": lambda: TrancheAnalytics(
        RESULT, "SYN"
    ).weighted_average_life(),
    "ScenarioRunner.run_all": lambda: ScenarioRunner("d.yaml", []).run_all(),  # type: ignore[arg-type]
    "ReportGenerator.cashflow_report": lambda: ReportGenerator().cashflow_report(RESULT),
}


@pytest.mark.parametrize("name", sorted(PENDING))
def test_pending_method_raises_informative_error(name: str) -> None:
    with pytest.raises(FinancialLogicNotImplementedError) as info:
        PENDING[name]()
    message = str(info.value)
    assert "NOT STARTED" in message
    assert "Phase" in message
    assert isinstance(info.value, NotImplementedError)


def test_pending_methods_have_docstrings() -> None:
    owners = [
        Loan,
        CollateralPool,
        Tranche,
        PortfolioMetrics,
        CollateralAdjustments,
        OCTest,
        ICTest,
        InterestWaterfall,
        PrincipalWaterfall,
        ReinvestmentManager,
        CLOEngine,
        FinancialValidator,
        ReconciliationEngine,
    ]
    for cls in owners:
        for name, member in inspect.getmembers(cls, inspect.isfunction):
            if not name.startswith("_"):
                assert inspect.getdoc(member), f"{cls.__name__}.{name} lacks a docstring"
