"""Result containers: per-period cash flows, test outcomes and full simulations."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any

from clo_modeler.core.conventions import Money
from clo_modeler.exceptions import not_implemented

if TYPE_CHECKING:
    import pandas as pd


@dataclass(frozen=True, slots=True)
class CheckOutcome:
    """Outcome of one coverage, compliance or validation check.

    Attributes:
        name: Check identifier (e.g. ``"Class A/B OC"``).
        value: Computed value (ratio, amount or count), ``None`` if not computable.
        threshold: Contractual threshold, ``None`` if TBD.
        passed: ``True``/``False``, or ``None`` if the check could not be evaluated.
        detail: Human-readable explanation.
    """

    name: str
    value: float | None
    threshold: float | None
    passed: bool | None
    detail: str = ""


@dataclass(slots=True)
class PeriodCashflows:
    """Cash flows and test results for one payment period.

    Collateral-side and liability-side amounts are kept as name -> amount maps so
    that categories can follow the indenture's definitions exactly once known.

    Attributes:
        period: Payment period index (1 = first Payment Date).
        payment_date: Payment Date.
        interest_proceeds: Collateral interest collections by category.
        principal_proceeds: Collateral principal collections by category.
        tranche_interest_paid: Interest paid by tranche_id.
        tranche_principal_paid: Principal paid by tranche_id.
        tranche_interest_deferred: Interest deferred (capitalised) by tranche_id.
        fees_paid: Fees and expenses paid by payee.
        coverage_tests: OC/IC outcomes.
        compliance_tests: Portfolio test outcomes.
        waterfall_trace: Ordered payment-step records for debugging.
    """

    period: int
    payment_date: date | None = None
    interest_proceeds: dict[str, Money] = field(default_factory=dict)
    principal_proceeds: dict[str, Money] = field(default_factory=dict)
    tranche_interest_paid: dict[str, Money] = field(default_factory=dict)
    tranche_principal_paid: dict[str, Money] = field(default_factory=dict)
    tranche_interest_deferred: dict[str, Money] = field(default_factory=dict)
    fees_paid: dict[str, Money] = field(default_factory=dict)
    coverage_tests: list[CheckOutcome] = field(default_factory=list)
    compliance_tests: list[CheckOutcome] = field(default_factory=list)
    waterfall_trace: list[Mapping[str, Any]] = field(default_factory=list)

    def total_sources(self) -> Money:
        """Total cash available this period (interest + principal proceeds).

        Purpose: left-hand side of the cash-conservation identity.
        State mutation: none. Dependency: final proceeds categories (Phase 5).
        """
        raise not_implemented(
            "PeriodCashflows.total_sources",
            phase=5,
            dependency="Indenture definitions of Interest Proceeds and Principal Proceeds",
        )

    def total_uses(self) -> Money:
        """Total cash distributed this period (fees, interest, principal, residual).

        Purpose: right-hand side of the cash-conservation identity.
        State mutation: none. Dependency: final payment categories (Phase 5).
        """
        raise not_implemented(
            "PeriodCashflows.total_uses", phase=5, dependency="Priority of Payments"
        )


@dataclass(slots=True)
class SimulationResult:
    """All period results of one simulation run.

    Attributes:
        deal_id: Deal identifier.
        scenario_name: Scenario label.
        periods: Ordered :class:`PeriodCashflows`.
        metadata: Run metadata (package version, config hashes, timestamps).
    """

    deal_id: str
    scenario_name: str
    periods: list[PeriodCashflows] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def n_periods(self) -> int:
        """Number of simulated periods."""
        return len(self.periods)

    def tranche_cashflows(self) -> pd.DataFrame:
        """Tabulate tranche-level interest/principal by period.

        Output: DataFrame indexed by period with one column group per tranche.
        State mutation: none. Dependency: final PeriodCashflows schema (Phase 7).
        """
        raise not_implemented(
            "SimulationResult.tranche_cashflows", phase=7, dependency="Engine output schema"
        )

    def to_frame(self) -> pd.DataFrame:
        """Flatten all period results to a long-format DataFrame (Phase 10)."""
        raise not_implemented("SimulationResult.to_frame", phase=10, dependency="Reporting schema")


__all__ = ["CheckOutcome", "PeriodCashflows", "SimulationResult"]
