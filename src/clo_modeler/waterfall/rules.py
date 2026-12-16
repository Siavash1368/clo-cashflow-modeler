"""Payment rules: the data representation of one Priority of Payments clause."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from clo_modeler.core.conventions import Money


class PaymentCategory(StrEnum):
    """Broad type of a waterfall step. Exact steps come from the indenture."""

    TAXES_AND_FEES = "taxes_and_fees"
    ADMINISTRATIVE_EXPENSES = "administrative_expenses"
    MANAGEMENT_FEE = "management_fee"
    NOTE_INTEREST = "note_interest"
    NOTE_PRINCIPAL = "note_principal"
    COVERAGE_TEST_CURE = "coverage_test_cure"
    DEFERRED_INTEREST = "deferred_interest"
    RESERVE = "reserve"
    REINVESTMENT = "reinvestment"
    RESIDUAL = "residual"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class PaymentRule:
    """One clause of a Priority of Payments (immutable).

    The waterfall is a *data* sequence of ``PaymentRule`` objects interpreted by
    ``InterestWaterfall`` / ``PrincipalWaterfall``, so that clause order and
    wording can be checked line-by-line against the indenture.

    Attributes:
        step_id: Clause label exactly as in the indenture (e.g. ``"(A)"``, ``"(B)(i)"``).
        description: Short paraphrase of the clause.
        category: Broad category.
        payee: Tranche id, fee recipient or account name.
        cap: Fixed cap amount if the clause is capped (``None`` = uncapped or TBD).
        condition: Name of a condition (e.g. a coverage-test failure) gating the step.
        pro_rata_group: Steps in the same group are paid pro rata.
        source_section: Indenture section reference — required before use.
        params: Extra clause-specific parameters.
    """

    step_id: str
    description: str
    category: PaymentCategory
    payee: str | None = None
    cap: Money | None = None
    condition: str | None = None
    pro_rata_group: str | None = None
    source_section: str | None = None
    params: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.step_id.strip():
            raise ValueError("step_id must be non-empty")


@dataclass(slots=True)
class WaterfallResult:
    """Outcome of executing a waterfall once.

    Attributes:
        payments: Amount paid per ``step_id`` in execution order.
        unpaid: Amount due but unpaid per ``step_id``.
        remaining_cash: Cash left after the final step (should be zero unless retained).
        trace: Step-by-step records for debugging and reconciliation.
    """

    payments: dict[str, Money] = field(default_factory=dict)
    unpaid: dict[str, Money] = field(default_factory=dict)
    remaining_cash: Money = 0.0
    trace: list[dict[str, Any]] = field(default_factory=list)


__all__ = ["PaymentCategory", "PaymentRule", "WaterfallResult"]
