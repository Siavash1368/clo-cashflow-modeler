"""Interest, principal and enforcement Priorities of Payments.

Architectural note: the three waterfalls share the same *shape* — an ordered
tuple of ``PaymentRule`` applied to available cash — so they share one module
and a common constructor, but are separate classes (composition, no base-class
behaviour) because their inputs and cross-dependencies differ.
"""

from __future__ import annotations

from collections.abc import Sequence

from clo_modeler.core.conventions import Money
from clo_modeler.core.state import TransactionState
from clo_modeler.core.terms import DealTerms
from clo_modeler.exceptions import not_implemented
from clo_modeler.waterfall.rules import PaymentRule, WaterfallResult


def _validate_rules(rules: Sequence[PaymentRule]) -> tuple[PaymentRule, ...]:
    ids = [r.step_id for r in rules]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate step_id in waterfall rules")
    return tuple(rules)


class InterestWaterfall:
    """Priority of Payments applied to Interest Proceeds.

    Attributes:
        rules: Ordered clauses. Empty until transcribed from the indenture.
    State ownership: none — mutates the state passed to ``execute``.
    """

    def __init__(self, rules: Sequence[PaymentRule] = ()) -> None:
        self.rules = _validate_rules(rules)

    def execute(
        self, available: Money, state: TransactionState, terms: DealTerms, period: int
    ) -> WaterfallResult:
        """Distribute ``available`` interest proceeds clause by clause.

        Inputs: cash, current state, terms, period. Output: ``WaterfallResult``.
        State mutation: yes (tranche states, accounts).
        Dependency: Interest Priority of Payments; coverage-test cure mechanics;
        caps on senior expenses; interaction with principal waterfall.
        """
        raise not_implemented(
            "InterestWaterfall.execute", phase=5, dependency="Interest Priority of Payments"
        )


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
    ) -> WaterfallResult:
        """Distribute ``available`` principal proceeds clause by clause.

        Inputs: cash, state, terms, period, and the interest waterfall result
        (to pay interest shortfalls it left unpaid). Output: ``WaterfallResult``.
        State mutation: yes.
        Dependency: Principal Priority of Payments; reinvestment vs. sequential
        paydown; Special Redemption provisions.
        """
        raise not_implemented(
            "PrincipalWaterfall.execute", phase=5, dependency="Principal Priority of Payments"
        )


class EnforcementWaterfall:
    """Combined Priority of Payments after acceleration following an Event of Default.

    State ownership: none — mutates the state passed to ``execute``.
    """

    def __init__(self, rules: Sequence[PaymentRule] = ()) -> None:
        self.rules = _validate_rules(rules)

    def execute(
        self, available: Money, state: TransactionState, terms: DealTerms, period: int
    ) -> WaterfallResult:
        """Distribute all proceeds under the post-acceleration priority.

        State mutation: yes. Dependency: enforcement / post-acceleration priority clause.
        """
        raise not_implemented(
            "EnforcementWaterfall.execute", phase=6, dependency="Post-acceleration priority"
        )


__all__ = ["EnforcementWaterfall", "InterestWaterfall", "PrincipalWaterfall"]
