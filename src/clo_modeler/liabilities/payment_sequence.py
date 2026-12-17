"""Application of cash through a Note Payment Sequence.

MFIC (Indenture §1.1 "Note Payment Sequence"): principal of A-1, then A-2,
then B; then Class C interest (excluding Deferred Interest), Class C Deferred
Interest and Class C principal; then the same for Class D. The sequence is
data — ``(action, tranche_id)`` pairs held on :class:`DealTerms` — so the same
function serves any transaction.
"""

from __future__ import annotations

from collections.abc import Sequence

from clo_modeler.core.conventions import Money
from clo_modeler.liabilities.capital_structure import CapitalStructure

SequencePayment = tuple[str, str, Money]
"""``(action, tranche_id, amount paid)``."""


def amount_outstanding(cs: CapitalStructure, sequence: Sequence[tuple[str, str]]) -> Money:
    """Total that the sequence could absorb (interest + deferred + principal)."""
    total = 0.0
    for action, tranche_id in sequence:
        state = cs.get(tranche_id).state
        if action == "principal":
            total += state.principal_balance
        elif action == "interest":
            total += state.interest_shortfall
        elif action == "deferred":
            total += state.deferred_interest
    return total


def apply_note_payment_sequence(
    cs: CapitalStructure, sequence: Sequence[tuple[str, str]], amount: Money
) -> tuple[Money, list[SequencePayment]]:
    """Apply ``amount`` through ``sequence``; return ``(unused cash, payments)``.

    Each step pays up to what is outstanding for that action and passes the
    remainder on. State mutation: yes (tranche states in ``cs``).
    """
    if amount < 0:
        raise ValueError("amount must be non-negative")
    remaining = amount
    payments: list[SequencePayment] = []
    for action, tranche_id in sequence:
        if remaining <= 1e-9:
            break
        tranche = cs.get(tranche_id)
        if action == "principal":
            paid = tranche.pay_principal(remaining)
        elif action == "interest":
            paid = tranche.pay_interest(remaining)
        elif action == "deferred":
            paid = tranche.pay_deferred_interest(remaining)
        else:
            raise ValueError(f"unknown sequence action {action!r}")
        if paid > 0:
            payments.append((action, tranche_id, paid))
        remaining -= paid
    return max(remaining, 0.0), payments


__all__ = ["SequencePayment", "amount_outstanding", "apply_note_payment_sequence"]
