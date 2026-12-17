"""Result containers: per-period cash flows, test outcomes and full simulations.

Cash-conservation identity used throughout (checked every period by
:class:`clo_modeler.validation.FinancialValidator`)::

    opening_cash + interest proceeds + principal proceeds
        == fees + note interest + deferred interest paid + note principal
           + subordinated distributions + collateral purchases
           + reserve deposits + closing_cash
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any

from clo_modeler.core.conventions import Money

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
        margin: Cushion to the threshold (``value - threshold`` for minimum tests,
            ``threshold - value`` for maximum tests); ``None`` if not meaningful.
        source: Contractual reference (e.g. ``"Indenture §1.1 'Required
            Overcollateralization Ratio'"``) or ``None`` for model-internal checks.
        category: Grouping label (``"coverage"``, ``"concentration"``, ...).
        data: Supporting numbers (numerator, denominator, cure amount, ...).
    """

    name: str
    value: float | None
    threshold: float | None
    passed: bool | None
    detail: str = ""
    margin: float | None = None
    source: str | None = None
    category: str = ""
    data: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Flat dictionary representation (for DataFrames and reports)."""
        out: dict[str, Any] = {
            "name": self.name,
            "category": self.category,
            "value": self.value,
            "threshold": self.threshold,
            "passed": self.passed,
            "margin": self.margin,
            "detail": self.detail,
            "source": self.source,
        }
        for key, value in self.data.items():
            out[f"data.{key}"] = value
        return out


def _sum(values: Mapping[str, Money]) -> Money:
    return float(sum(values.values()))


@dataclass(slots=True)
class PeriodCashflows:
    """Cash flows, balances and test results for one payment period.

    Collateral-side and liability-side amounts are kept as name -> amount maps
    so that categories follow the indenture's definitions.

    Attributes:
        period: Payment period index (1 = first Payment Date).
        payment_date: Payment Date.
        accrual_start / accrual_end: Note Interest Accrual Period ``[start, end)``.
        collection_start / collection_end: Collection Period used for collateral.
        reference_rate: Benchmark applied to the notes for the period.
        lifecycle: Lifecycle phase label (``"reinvestment"``, ``"amortization"``,
            ``"enforcement"``, ``"optional_redemption"``, ``"stated_maturity"``).
        opening_cash: Cash held in the accounts at the start of the period.
        interest_proceeds: Interest Proceeds by category.
        principal_proceeds: Principal Proceeds by category.
        fees_paid: Taxes, expenses and fees paid by payee.
        tranche_interest_due: Current-period interest accrued by tranche.
        tranche_interest_paid: Interest paid (current + defaulted interest) by tranche.
        tranche_interest_deferred: Interest newly deferred (capitalised) by tranche.
        tranche_deferred_interest_paid: Previously deferred interest repaid.
        tranche_principal_paid: Principal paid by tranche.
        tranche_balances: Ending outstanding balance (incl. deferred interest).
        tranche_interest_shortfall: Ending unpaid non-deferrable interest.
        subordinated_distributions: Cash paid to the subordinated notes / equity.
        collateral_purchases: Cash spent buying collateral (reinvestment).
        reserve_deposits: Cash deposited to reserve accounts (leaves the waterfall).
        closing_cash: Cash retained in the accounts after the payment date.
        collateral: Collateral roll-forward amounts (par, defaults, losses, ...).
        coverage_tests: OC/IC outcomes (as of the Determination Date).
        compliance_tests: Portfolio test outcomes.
        validation: Model-internal accounting checks for the period.
        events: Lifecycle event descriptions recognised in the period.
        waterfall_trace: Ordered payment-step records (audit trail).
    """

    period: int
    payment_date: date | None = None
    accrual_start: date | None = None
    accrual_end: date | None = None
    collection_start: date | None = None
    collection_end: date | None = None
    reference_rate: float | None = None
    lifecycle: str = ""
    opening_cash: Money = 0.0
    interest_proceeds: dict[str, Money] = field(default_factory=dict)
    principal_proceeds: dict[str, Money] = field(default_factory=dict)
    fees_paid: dict[str, Money] = field(default_factory=dict)
    tranche_interest_due: dict[str, Money] = field(default_factory=dict)
    tranche_interest_paid: dict[str, Money] = field(default_factory=dict)
    tranche_interest_deferred: dict[str, Money] = field(default_factory=dict)
    tranche_deferred_interest_paid: dict[str, Money] = field(default_factory=dict)
    tranche_principal_paid: dict[str, Money] = field(default_factory=dict)
    tranche_balances: dict[str, Money] = field(default_factory=dict)
    tranche_interest_shortfall: dict[str, Money] = field(default_factory=dict)
    subordinated_distributions: Money = 0.0
    collateral_purchases: Money = 0.0
    reserve_deposits: Money = 0.0
    closing_cash: Money = 0.0
    collateral: dict[str, Money] = field(default_factory=dict)
    coverage_tests: list[CheckOutcome] = field(default_factory=list)
    compliance_tests: list[CheckOutcome] = field(default_factory=list)
    validation: list[CheckOutcome] = field(default_factory=list)
    events: list[str] = field(default_factory=list)
    waterfall_trace: list[Mapping[str, Any]] = field(default_factory=list)

    # ------------------------------------------------------------ identities
    def total_proceeds(self) -> Money:
        """Interest Proceeds + Principal Proceeds collected for the period."""
        return _sum(self.interest_proceeds) + _sum(self.principal_proceeds)

    def total_sources(self) -> Money:
        """Total cash available: opening cash + interest + principal proceeds.

        Left-hand side of the cash-conservation identity. State mutation: none.
        """
        return self.opening_cash + self.total_proceeds()

    def total_uses(self) -> Money:
        """Total cash applied plus cash retained.

        Right-hand side of the cash-conservation identity: fees, note interest,
        deferred interest repaid, note principal, subordinated distributions,
        collateral purchases, reserve deposits and closing cash.
        """
        return (
            _sum(self.fees_paid)
            + _sum(self.tranche_interest_paid)
            + _sum(self.tranche_deferred_interest_paid)
            + _sum(self.tranche_principal_paid)
            + self.subordinated_distributions
            + self.collateral_purchases
            + self.reserve_deposits
            + self.closing_cash
        )

    def total_note_distributions(self) -> Money:
        """Cash paid to secured noteholders (interest + deferred + principal)."""
        return (
            _sum(self.tranche_interest_paid)
            + _sum(self.tranche_deferred_interest_paid)
            + _sum(self.tranche_principal_paid)
        )

    def coverage_failures(self) -> list[str]:
        """Names of coverage tests that failed this period."""
        return [c.name for c in self.coverage_tests if c.passed is False]

    def diverted_interest(self) -> Money:
        """Interest Proceeds applied to note principal due to coverage-test failures."""
        return float(
            sum(
                float(step.get("paid", 0.0))
                for step in self.waterfall_trace
                if step.get("waterfall") == "interest"
                and step.get("category") == "coverage_test_cure"
            )
        )


@dataclass(slots=True)
class SimulationResult:
    """All period results of one simulation run.

    Attributes:
        deal_id: Deal identifier.
        scenario_name: Scenario label.
        periods: Ordered :class:`PeriodCashflows`.
        metadata: Run metadata (package version, config hashes, provenance labels).
        tranche_ids: Tranche identifiers in seniority order.
        subordinated_ids: Identifiers of residual / subordinated classes.
        original_balances: Original principal by tranche.
        closing_date: Transaction closing date (time origin for analytics).
    """

    deal_id: str
    scenario_name: str
    periods: list[PeriodCashflows] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    tranche_ids: tuple[str, ...] = ()
    subordinated_ids: tuple[str, ...] = ()
    original_balances: dict[str, Money] = field(default_factory=dict)
    closing_date: date | None = None

    @property
    def n_periods(self) -> int:
        """Number of simulated periods."""
        return len(self.periods)

    def tranche_cashflows(self) -> pd.DataFrame:
        """Long-format tranche cash flow table (one row per period x tranche).

        Columns: period, payment_date, tranche_id, interest_due, interest_paid,
        interest_deferred, deferred_interest_paid, principal_paid, total_paid,
        ending_balance, interest_shortfall, bond_factor. Subordinated notes are
        included with their residual distributions in ``total_paid``.
        """
        import pandas as pd

        rows: list[dict[str, Any]] = []
        for p in self.periods:
            for tid in self.tranche_ids:
                interest = p.tranche_interest_paid.get(tid, 0.0)
                deferred_paid = p.tranche_deferred_interest_paid.get(tid, 0.0)
                principal = p.tranche_principal_paid.get(tid, 0.0)
                residual = p.subordinated_distributions if tid in self.subordinated_ids else 0.0
                balance = p.tranche_balances.get(tid, 0.0)
                original = self.original_balances.get(tid, 0.0)
                rows.append(
                    {
                        "period": p.period,
                        "payment_date": p.payment_date,
                        "tranche_id": tid,
                        "interest_due": p.tranche_interest_due.get(tid, 0.0),
                        "interest_paid": interest,
                        "interest_deferred": p.tranche_interest_deferred.get(tid, 0.0),
                        "deferred_interest_paid": deferred_paid,
                        "principal_paid": principal,
                        "residual_paid": residual,
                        "total_paid": interest + deferred_paid + principal + residual,
                        "ending_balance": balance,
                        "interest_shortfall": p.tranche_interest_shortfall.get(tid, 0.0),
                        "bond_factor": balance / original if original else float("nan"),
                    }
                )
        return pd.DataFrame(rows)

    def to_frame(self) -> pd.DataFrame:
        """One row per period with pool, cash and tranche columns flattened."""
        import pandas as pd

        rows: list[dict[str, Any]] = []
        for p in self.periods:
            row: dict[str, Any] = {
                "period": p.period,
                "payment_date": p.payment_date,
                "lifecycle": p.lifecycle,
                "reference_rate": p.reference_rate,
                "opening_cash": p.opening_cash,
                "interest_proceeds": sum(p.interest_proceeds.values()),
                "principal_proceeds": sum(p.principal_proceeds.values()),
                "fees_paid": sum(p.fees_paid.values()),
                "note_interest_paid": sum(p.tranche_interest_paid.values()),
                "note_principal_paid": sum(p.tranche_principal_paid.values()),
                "deferred_interest_paid": sum(p.tranche_deferred_interest_paid.values()),
                "interest_deferred": sum(p.tranche_interest_deferred.values()),
                "subordinated_distributions": p.subordinated_distributions,
                "collateral_purchases": p.collateral_purchases,
                "reserve_deposits": p.reserve_deposits,
                "closing_cash": p.closing_cash,
                "diverted_interest": p.diverted_interest(),
                "coverage_failures": ";".join(p.coverage_failures()),
                "events": ";".join(p.events),
            }
            for key, value in p.collateral.items():
                row[f"collateral.{key}"] = value
            for tid, bal in p.tranche_balances.items():
                row[f"balance.{tid}"] = bal
            for check in p.coverage_tests:
                row[f"test.{check.name}"] = check.value
            rows.append(row)
        return pd.DataFrame(rows)

    def coverage_frame(self) -> pd.DataFrame:
        """Long-format coverage-test table (period x test)."""
        import pandas as pd

        rows = [
            {"period": p.period, "payment_date": p.payment_date, **c.as_dict()}
            for p in self.periods
            for c in p.coverage_tests
        ]
        return pd.DataFrame(rows)

    def validation_frame(self) -> pd.DataFrame:
        """Long-format validation-check table (period x check)."""
        import pandas as pd

        rows = [
            {"period": p.period, "payment_date": p.payment_date, **c.as_dict()}
            for p in self.periods
            for c in p.validation
        ]
        return pd.DataFrame(rows)

    def trace_frame(self) -> pd.DataFrame:
        """Full waterfall audit trace (one row per executed payment step)."""
        import pandas as pd

        rows = [
            {"period": p.period, "payment_date": p.payment_date, **dict(step)}
            for p in self.periods
            for step in p.waterfall_trace
        ]
        return pd.DataFrame(rows)

    def validation_passed(self) -> bool:
        """``True`` if no model-internal validation check failed in any period."""
        return all(c.passed is not False for p in self.periods for c in p.validation)


__all__ = ["CheckOutcome", "PeriodCashflows", "SimulationResult"]
