"""Interest, principal and enforcement Priorities of Payments.

Architectural note: the three waterfalls share the same *shape* — an ordered
tuple of ``PaymentRule`` applied to available cash — so they share one
interpreter (:func:`execute_rules`), but are separate classes because their
cash sources and cross-dependencies differ:

* the interest waterfall applies Interest Proceeds and cures coverage-test
  failures without reducing the OC numerator;
* the principal waterfall applies Principal Proceeds (pays interest-waterfall
  shortfalls first, cures with numerator reduction, reinvests or amortizes);
* the enforcement waterfall applies all proceeds after acceleration, at
  Stated Maturity or on a failed Optional Redemption (MFIC §11.1(a)(iii)).

Every executed or skipped clause is written to the audit trace with the cash
before and after, the amount due, the amount paid, the unpaid remainder, the
condition applied and an explanation.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from clo_modeler.core.conventions import Money
from clo_modeler.core.state import TransactionState
from clo_modeler.core.terms import DealTerms
from clo_modeler.exceptions import UnsupportedContractualFeatureError
from clo_modeler.liabilities.payment_sequence import (
    amount_outstanding,
    apply_note_payment_sequence,
)
from clo_modeler.waterfall.rules import (
    PaymentCategory,
    PaymentRule,
    WaterfallContext,
    WaterfallResult,
)

_FEE_CATEGORIES = {
    PaymentCategory.TAXES_AND_FEES,
    PaymentCategory.ADMINISTRATIVE_EXPENSES,
    PaymentCategory.MANAGEMENT_FEE,
}


def _validate_rules(rules: Sequence[PaymentRule]) -> tuple[PaymentRule, ...]:
    ids = [r.step_id for r in rules]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate step_id in waterfall rules")
    return tuple(rules)


def _add(mapping: dict[str, Money], key: str, amount: Money) -> None:
    if amount:
        mapping[key] = mapping.get(key, 0.0) + amount


# ---------------------------------------------------------------- conditions
def evaluate_condition(
    rule: PaymentRule, state: TransactionState, context: WaterfallContext, cash: Money
) -> tuple[bool, str]:
    """Evaluate a rule's gating condition; return ``(met, explanation)``."""
    cond = rule.condition
    if not cond:
        return True, "unconditional"
    name, _, arg = cond.partition(":")
    if name == "in_reinvestment_period":
        return context.in_reinvestment_period, (
            "during the Reinvestment Period"
            if context.in_reinvestment_period
            else "skipped: Reinvestment Period has ended"
        )
    if name == "after_reinvestment_period":
        return (not context.in_reinvestment_period), (
            "after the Reinvestment Period"
            if not context.in_reinvestment_period
            else "skipped: still in the Reinvestment Period"
        )
    if name == "coverage_fail":
        failed = arg in context.failing_groups
        return failed, (
            f"Class {arg} Coverage Tests failed on the Determination Date"
            if failed
            else f"skipped: Class {arg} Coverage Tests satisfied"
        )
    if name == "controlling_class":
        current = state.capital_structure.controlling_class()
        return current == arg, (
            f"Class {arg} is the Controlling Class"
            if current == arg
            else f"skipped: Controlling Class is {current}, not {arg}"
        )
    if name == "redemption_date":
        return context.is_redemption_date, (
            "Payment Date is a Redemption Date"
            if context.is_redemption_date
            else "skipped: not a Redemption Date"
        )
    if name == "rating_confirmation_failure":
        return context.rating_confirmation_failure, (
            "S&P rating confirmation outstanding"
            if context.rating_confirmation_failure
            else "skipped: initial ratings assumed confirmed (scenario assumption)"
        )
    if name == "special_redemption":
        return False, "skipped: Special Redemption not elected (scenario assumption)"
    if name == "incentive_hurdle_met":
        met = bool(context.incentive_hurdle_met and context.incentive_hurdle_met(cash))
        return met, ("incentive hurdle met" if met else "skipped: incentive hurdle not met")
    raise ValueError(f"unsupported waterfall condition {cond!r} in rule {rule.step_id}")


# ------------------------------------------------------------- amounts due
def _amount_due(
    rule: PaymentRule,
    cash: Money,
    state: TransactionState,
    context: WaterfallContext,
    waterfall: str,
) -> Money:
    cat = rule.category
    cs = state.capital_structure
    if cat in _FEE_CATEGORIES:
        if "pct_of_remaining" in rule.params:
            return float(rule.params["pct_of_remaining"]) * cash
        return context.fee_due.get(rule.payee or "", 0.0)
    if cat is PaymentCategory.NOTE_INTEREST:
        return cs.get(_payee(rule)).state.interest_shortfall
    if cat is PaymentCategory.DEFERRED_INTEREST:
        return cs.get(_payee(rule)).state.deferred_interest
    if cat is PaymentCategory.NOTE_PRINCIPAL:
        if rule.params.get("sequence"):
            return amount_outstanding(cs, context.note_payment_sequence)
        return cs.get(_payee(rule)).state.principal_balance
    if cat is PaymentCategory.COVERAGE_TEST_CURE:
        group = str(rule.params.get("group", ""))
        if context.coverage is None or context.coverage_inputs is None:
            raise UnsupportedContractualFeatureError(
                f"rule {rule.step_id}: coverage cure requires coverage tests"
            )
        if group not in context.failing_groups:
            return 0.0
        return context.coverage.cure_amount(
            cs,
            context.coverage_inputs,
            group,
            context.period,
            cash,
            numerator_reduces=(waterfall == "principal"),
        )
    if cat is PaymentCategory.REINVESTMENT:
        return cash if context.manager_reinvests else 0.0
    if cat is PaymentCategory.RESERVE:
        return context.reserve_amount
    if cat is PaymentCategory.RESIDUAL:
        return cash
    raise UnsupportedContractualFeatureError(
        f"rule {rule.step_id} ({rule.description}) was triggered but is not modeled"
    )


def _payee(rule: PaymentRule) -> str:
    if not rule.payee:
        raise ValueError(f"rule {rule.step_id} requires a payee")
    return rule.payee


# ----------------------------------------------------------------- payments
def _pay(
    rule: PaymentRule,
    amount: Money,
    state: TransactionState,
    context: WaterfallContext,
    result: WaterfallResult,
) -> Money:
    """Apply ``amount`` to ``rule``; return cash actually used."""
    if amount <= 0:
        return 0.0
    cat = rule.category
    cs = state.capital_structure
    if cat in _FEE_CATEGORIES:
        payee = _payee(rule)
        if "pct_of_remaining" not in rule.params:
            context.fee_due[payee] = max(context.fee_due.get(payee, 0.0) - amount, 0.0)
        _add(result.fees_paid, payee, amount)
        return amount
    if cat is PaymentCategory.NOTE_INTEREST:
        paid = cs.get(_payee(rule)).pay_interest(amount)
        _add(result.interest_paid, _payee(rule), paid)
        return paid
    if cat is PaymentCategory.DEFERRED_INTEREST:
        paid = cs.get(_payee(rule)).pay_deferred_interest(amount)
        _add(result.deferred_interest_paid, _payee(rule), paid)
        return paid
    if cat in (PaymentCategory.NOTE_PRINCIPAL, PaymentCategory.COVERAGE_TEST_CURE) and (
        cat is PaymentCategory.COVERAGE_TEST_CURE or rule.params.get("sequence")
    ):
        unused, payments = apply_note_payment_sequence(cs, context.note_payment_sequence, amount)
        for action, tranche_id, paid in payments:
            target = {
                "principal": result.principal_paid,
                "interest": result.interest_paid,
                "deferred": result.deferred_interest_paid,
            }[action]
            _add(target, tranche_id, paid)
        used = amount - unused
        if cat is PaymentCategory.COVERAGE_TEST_CURE:
            _add(result.cure_paid, str(rule.params.get("group", "")), used)
        return used
    if cat is PaymentCategory.NOTE_PRINCIPAL:
        paid = cs.get(_payee(rule)).pay_principal(amount)
        _add(result.principal_paid, _payee(rule), paid)
        return paid
    if cat is PaymentCategory.REINVESTMENT:
        result.reinvestment_cash += amount
        return amount
    if cat is PaymentCategory.RESERVE:
        result.reserve_deposits += amount
        return amount
    if cat is PaymentCategory.RESIDUAL:
        cs.get(_payee(rule)).pay_residual(amount)
        result.residual_paid += amount
        return amount
    raise UnsupportedContractualFeatureError(f"rule {rule.step_id} cannot be paid")


def _trace(
    waterfall: str,
    rule: PaymentRule,
    *,
    cash_before: Money,
    due: Money,
    paid: Money,
    met: bool,
    explanation: str,
) -> dict[str, Any]:
    return {
        "waterfall": waterfall,
        "step_id": rule.step_id,
        "description": rule.description,
        "category": rule.category.value,
        "payee": rule.payee,
        "clause": rule.source_section,
        "condition": rule.condition,
        "condition_met": met,
        "cash_before": cash_before,
        "amount_due": due,
        "paid": paid,
        "unpaid": max(due - paid, 0.0),
        "cash_after": cash_before - paid,
        "explanation": explanation,
    }


def execute_rules(
    waterfall: str,
    rules: Sequence[PaymentRule],
    available: Money,
    state: TransactionState,
    context: WaterfallContext,
) -> WaterfallResult:
    """Apply ``available`` cash clause by clause (shared interpreter).

    State mutation: yes (tranche states, fee dues in ``context``).
    """
    if available < -1e-6:
        raise ValueError("available cash must be non-negative")
    result = WaterfallResult()
    cash = max(available, 0.0)
    i = 0
    while i < len(rules):
        rule = rules[i]
        group = [rule]
        if rule.pro_rata_group:
            j = i + 1
            while j < len(rules) and rules[j].pro_rata_group == rule.pro_rata_group:
                group.append(rules[j])
                j += 1
        i += len(group)

        evaluated = [(r, *evaluate_condition(r, state, context, cash)) for r in group]
        active = [(r, why) for r, met, why in evaluated if met]
        for r, met, why in evaluated:
            if not met:
                result.trace.append(
                    _trace(
                        waterfall,
                        r,
                        cash_before=cash,
                        due=0.0,
                        paid=0.0,
                        met=False,
                        explanation=why,
                    )
                )
        if not active:
            continue
        dues = []
        for r, _ in active:
            due = _amount_due(r, cash, state, context, waterfall)
            if r.cap is not None:
                due = min(due, r.cap)
            dues.append(due)
        total_due = sum(dues)
        share = 1.0 if total_due <= cash or total_due <= 0 else cash / total_due
        for (r, why), due in zip(active, dues, strict=True):
            cash_before = cash
            pay = min(due * share, cash)
            paid = _pay(r, pay, state, context, result)
            cash -= paid
            _add(result.payments, r.step_id, paid)
            if due - paid > 1e-6:
                result.unpaid[r.step_id] = due - paid
            explanation = why
            if paid + 1e-6 < due:
                explanation += "; insufficient cash" if share < 1.0 or cash <= 1e-6 else ""
            if len(active) > 1:
                explanation += f"; pro rata group {r.pro_rata_group}"
            result.trace.append(
                _trace(
                    waterfall,
                    r,
                    cash_before=cash_before,
                    due=due,
                    paid=paid,
                    met=True,
                    explanation=explanation,
                )
            )
    result.remaining_cash = cash
    return result


class InterestWaterfall:
    """Priority of Payments applied to Interest Proceeds.

    Attributes:
        rules: Ordered clauses; empty means "use ``terms.interest_rules``".
    State ownership: none — mutates the state passed to ``execute``.
    """

    def __init__(self, rules: Sequence[PaymentRule] = ()) -> None:
        self.rules = _validate_rules(rules)

    def execute(
        self,
        available: Money,
        state: TransactionState,
        terms: DealTerms,
        period: int,
        context: WaterfallContext | None = None,
    ) -> WaterfallResult:
        """Distribute ``available`` interest proceeds clause by clause.

        Inputs: cash, current state, terms, period and the period context.
        Output: ``WaterfallResult``. State mutation: yes (tranche states).
        """
        rules = self.rules or _validate_rules(terms.interest_rules)
        if not rules:
            raise UnsupportedContractualFeatureError("no interest Priority of Payments rules")
        ctx = context or WaterfallContext(
            period=period, note_payment_sequence=terms.note_payment_sequence
        )
        return execute_rules("interest", rules, available, state, ctx)


class PrincipalWaterfall:
    """Priority of Payments applied to Principal Proceeds.

    State ownership: none — mutates the state passed to ``execute``.
    """

    def __init__(self, rules: Sequence[PaymentRule] = ()) -> None:
        self.rules = _validate_rules(rules)

    def execute(
        self,
        available: Money,
        state: TransactionState,
        terms: DealTerms,
        period: int,
        interest_result: WaterfallResult | None = None,
        context: WaterfallContext | None = None,
    ) -> WaterfallResult:
        """Distribute ``available`` principal proceeds clause by clause.

        Interest-waterfall shortfalls are visible through the tranche states
        and the shared ``context.fee_due`` (so clauses such as MFIC principal
        (A) pay only what the interest waterfall left unpaid);
        ``interest_result`` is accepted for traceability.
        Output: ``WaterfallResult``. State mutation: yes.
        """
        del interest_result  # unpaid amounts are carried in state/context
        rules = self.rules or _validate_rules(terms.principal_rules)
        if not rules:
            raise UnsupportedContractualFeatureError("no principal Priority of Payments rules")
        ctx = context or WaterfallContext(
            period=period, note_payment_sequence=terms.note_payment_sequence
        )
        return execute_rules("principal", rules, available, state, ctx)


class EnforcementWaterfall:
    """Combined Priority of Payments after acceleration, at Stated Maturity
    or on a failed Optional Redemption.

    State ownership: none — mutates the state passed to ``execute``.
    """

    def __init__(self, rules: Sequence[PaymentRule] = ()) -> None:
        self.rules = _validate_rules(rules)

    def execute(
        self,
        available: Money,
        state: TransactionState,
        terms: DealTerms,
        period: int,
        context: WaterfallContext | None = None,
    ) -> WaterfallResult:
        """Distribute all proceeds under the post-acceleration priority.

        State mutation: yes.
        """
        rules = self.rules or _validate_rules(terms.enforcement_rules)
        if not rules:
            raise UnsupportedContractualFeatureError("no enforcement Priority of Payments rules")
        ctx = context or WaterfallContext(
            period=period, note_payment_sequence=terms.note_payment_sequence
        )
        return execute_rules("enforcement", rules, available, state, ctx)


__all__ = [
    "EnforcementWaterfall",
    "InterestWaterfall",
    "PrincipalWaterfall",
    "evaluate_condition",
    "execute_rules",
]
