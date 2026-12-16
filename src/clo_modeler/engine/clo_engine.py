"""The period-step transaction engine.

Conceptual interface::

    next_state, period_cashflows = engine.step(current_state, deal_terms, scenario)
"""

from __future__ import annotations

from dataclasses import dataclass

from clo_modeler.collateral.engine import CollateralCashflowEngine
from clo_modeler.core.results import PeriodCashflows, SimulationResult
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.core.state import TransactionState
from clo_modeler.core.terms import DealTerms
from clo_modeler.coverage.ic import ICTest
from clo_modeler.coverage.oc import OCTest
from clo_modeler.exceptions import not_implemented
from clo_modeler.lifecycle.reinvestment import ReinvestmentManager
from clo_modeler.waterfall.priority import (
    EnforcementWaterfall,
    InterestWaterfall,
    PrincipalWaterfall,
)


@dataclass(slots=True)
class CLOEngine:
    """Composes the components that advance a transaction by one period.

    Attributes:
        collateral_engine: Projects and classifies collateral cash.
        interest_waterfall / principal_waterfall / enforcement_waterfall: Priorities.
        oc_tests / ic_tests: Coverage tests in seniority order.
        reinvestment: Reinvestment manager (``None`` = no reinvestment modeled).

    State ownership: none. The engine is stateless between calls; all mutable
    state lives in ``TransactionState``.
    """

    collateral_engine: CollateralCashflowEngine
    interest_waterfall: InterestWaterfall
    principal_waterfall: PrincipalWaterfall
    enforcement_waterfall: EnforcementWaterfall
    oc_tests: tuple[OCTest, ...] = ()
    ic_tests: tuple[ICTest, ...] = ()
    reinvestment: ReinvestmentManager | None = None

    def step(
        self, state: TransactionState, terms: DealTerms, scenario: ScenarioAssumptions
    ) -> tuple[TransactionState, PeriodCashflows]:
        """Advance one payment period.

        Sequence (provisional, to be confirmed against the indenture's
        Determination Date / Payment Date mechanics):
        1. project collateral cash; 2. classify proceeds; 3. compute coverage tests;
        4. run interest waterfall; 5. reinvest or run principal waterfall;
        6. record events; 7. return the new state and period cash flows.

        Output: ``(next_state, period_cashflows)``.
        State mutation: none on the input — operates on a copy (TransactionState.copy).
        """
        raise not_implemented("CLOEngine.step", phase=7, dependency="Phases 2-6 components")

    def run(
        self,
        initial_state: TransactionState,
        terms: DealTerms,
        scenario: ScenarioAssumptions,
        max_periods: int | None = None,
    ) -> SimulationResult:
        """Repeat ``step`` until maturity, full redemption or ``max_periods``.

        Output: ``SimulationResult``. State mutation: none on ``initial_state``.
        Dependency: termination conditions (Stated Maturity, redemption).
        """
        raise not_implemented("CLOEngine.run", phase=7, dependency="CLOEngine.step")


__all__ = ["CLOEngine"]
