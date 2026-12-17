"""Financial invariants that must hold regardless of contractual detail.

These checks are model-internal accounting identities: cash cannot be created
or destroyed, balances cannot go negative, roll-forwards must tie. Passing
them shows internal consistency — not agreement with a trustee report or a
third-party model.
"""

from __future__ import annotations

from collections.abc import Sequence

from clo_modeler.core.conventions import MONEY_TOLERANCE, Money
from clo_modeler.core.results import CheckOutcome, PeriodCashflows
from clo_modeler.core.state import TransactionState
from clo_modeler.exceptions import CashConservationError, StateIntegrityError

DEFAULT_TOLERANCE: Money = MONEY_TOLERANCE
"""Absolute tolerance (USD) for conservation checks — ASSUMPTIONS A-002."""


def _outcome(name: str, difference: float, tolerance: float, detail: str) -> CheckOutcome:
    return CheckOutcome(
        name=name,
        value=difference,
        threshold=tolerance,
        passed=abs(difference) <= tolerance,
        detail=detail,
        margin=tolerance - abs(difference),
        category="validation",
    )


class FinancialValidator:
    """Checks model-internal accounting identities each period.

    Attributes:
        tolerance: Absolute currency tolerance.
    """

    def __init__(self, tolerance: Money = DEFAULT_TOLERANCE) -> None:
        if tolerance < 0:
            raise ValueError("tolerance must be non-negative")
        self.tolerance = tolerance

    def check_cash_conservation(self, period: PeriodCashflows) -> CheckOutcome:
        """Sources of cash == uses of cash + retained cash, within tolerance.

        Inputs: one period's cash flows. Output: ``CheckOutcome`` whose value is
        ``sources - uses``. State mutation: none.
        """
        sources, uses = period.total_sources(), period.total_uses()
        return _outcome(
            "cash_conservation",
            sources - uses,
            self.tolerance,
            f"sources {sources:,.2f} vs uses {uses:,.2f}",
        )

    def check_collateral_balances(
        self, before: TransactionState, after: TransactionState, period: PeriodCashflows
    ) -> CheckOutcome:
        """Performing-par roll-forward.

        ``opening - defaults - scheduled - prepayments - sold + purchased == closing``.
        State mutation: none.
        """
        c = period.collateral
        opening = before.pool.calculate_par_balance()
        expected = (
            opening
            - c.get("defaults", 0.0)
            - c.get("scheduled_principal", 0.0)
            - c.get("prepayments", 0.0)
            - c.get("sold_par", 0.0)
            + c.get("purchased_par", 0.0)
        )
        closing = after.pool.calculate_par_balance()
        return _outcome(
            "collateral_par_rollforward",
            expected - closing,
            self.tolerance,
            f"expected {expected:,.2f} vs closing {closing:,.2f}",
        )

    def check_defaulted_balances(
        self, before: TransactionState, after: TransactionState, period: PeriodCashflows
    ) -> CheckOutcome:
        """Defaulted-par roll-forward.

        ``opening + defaults - recoveries - recovery losses - sold == closing``:
        every defaulted dollar is either still pending, recovered in cash or
        written off as a realized loss.
        """
        c = period.collateral
        opening = before.pool.defaulted_balance()
        expected = (
            opening
            + c.get("defaults", 0.0)
            - c.get("recoveries", 0.0)
            - c.get("recovery_losses", 0.0)
            - c.get("sold_defaulted_par", 0.0)
        )
        closing = after.pool.defaulted_balance()
        return _outcome(
            "defaulted_par_rollforward",
            expected - closing,
            self.tolerance,
            f"expected {expected:,.2f} vs closing {closing:,.2f}",
        )

    def check_tranche_balances(
        self, before: TransactionState, after: TransactionState, period: PeriodCashflows
    ) -> list[CheckOutcome]:
        """Note roll-forward per class.

        ``opening - principal paid - deferred interest repaid + interest deferred
        == closing``. State mutation: none.
        """
        out = []
        for tranche in before.capital_structure:
            tid = tranche.tranche_id
            expected = (
                tranche.state.current_balance
                - period.tranche_principal_paid.get(tid, 0.0)
                - period.tranche_deferred_interest_paid.get(tid, 0.0)
                + period.tranche_interest_deferred.get(tid, 0.0)
            )
            closing = after.capital_structure.get(tid).state.current_balance
            out.append(
                _outcome(
                    f"note_rollforward:{tid}",
                    expected - closing,
                    self.tolerance,
                    f"Class {tid}: expected {expected:,.2f} vs closing {closing:,.2f}",
                )
            )
        return out

    def check_non_negative(self, after: TransactionState) -> CheckOutcome:
        """No negative balance anywhere (loans, notes, accounts, interest buckets)."""
        values = [loan.state.current_par for loan in after.pool]
        values += [loan.state.defaulted_par for loan in after.pool]
        for t in after.capital_structure:
            values += [
                t.state.current_balance,
                t.state.interest_shortfall,
                t.state.deferred_interest,
            ]
        values += list(after.accounts.balances.values())
        worst = min(values, default=0.0)
        return CheckOutcome(
            name="non_negative_balances",
            value=worst,
            threshold=-self.tolerance,
            passed=worst >= -self.tolerance,
            detail=f"minimum balance {worst:,.2f}",
            category="validation",
        )

    def check_no_overpayment(
        self, before: TransactionState, period: PeriodCashflows
    ) -> CheckOutcome:
        """Principal paid <= opening principal; interest paid <= interest outstanding."""
        excess = 0.0
        for tranche in before.capital_structure.secured:
            tid = tranche.tranche_id
            principal_cap = tranche.state.principal_balance
            excess = max(excess, period.tranche_principal_paid.get(tid, 0.0) - principal_cap)
            interest_cap = tranche.state.interest_shortfall + period.tranche_interest_due.get(
                tid, 0.0
            )
            excess = max(excess, period.tranche_interest_paid.get(tid, 0.0) - interest_cap)
        return CheckOutcome(
            name="no_overpayment",
            value=excess,
            threshold=self.tolerance,
            passed=excess <= self.tolerance,
            detail=f"largest payment above amount owed: {excess:,.2f}",
            category="validation",
        )

    def validate_period(
        self, before: TransactionState, after: TransactionState, period: PeriodCashflows
    ) -> list[CheckOutcome]:
        """Run every invariant for one step."""
        return [
            self.check_cash_conservation(period),
            self.check_collateral_balances(before, after, period),
            self.check_defaulted_balances(before, after, period),
            *self.check_tranche_balances(before, after, period),
            self.check_non_negative(after),
            self.check_no_overpayment(before, period),
        ]

    @staticmethod
    def raise_on_failure(checks: Sequence[CheckOutcome]) -> None:
        """Raise the appropriate error if any check failed."""
        for check in checks:
            if check.passed is False:
                if check.name == "cash_conservation":
                    raise CashConservationError(check.detail)
                raise StateIntegrityError(f"{check.name}: {check.detail}")


__all__ = ["DEFAULT_TOLERANCE", "FinancialValidator"]
