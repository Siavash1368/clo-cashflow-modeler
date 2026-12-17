"""Lifecycle events recorded on the transaction state."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any


class EventType(StrEnum):
    """Generic CLO lifecycle events. Triggers are defined by the indenture.

    A coverage-test failure (cash diversion) is *not* an Event of Default; the
    MFIC Events of Default are listed in Indenture §5.1 (interest non-payment on
    the senior classes, the §5.1(g) par test, insolvency, etc.).
    """

    CLOSING = "closing"
    PAYMENT_DATE = "payment_date"
    END_OF_REINVESTMENT_PERIOD = "end_of_reinvestment_period"
    END_OF_NON_CALL_PERIOD = "end_of_non_call_period"
    COVERAGE_TEST_FAILURE = "coverage_test_failure"
    INTEREST_DEFERRAL = "interest_deferral"
    EVENT_OF_DEFAULT = "event_of_default"
    ACCELERATION = "acceleration"
    OPTIONAL_REDEMPTION = "optional_redemption"
    REFINANCING = "refinancing"
    COLLATERAL_PURCHASE = "collateral_purchase"
    CASH_DIVERSION = "cash_diversion"
    TERMINATION = "termination"
    STATED_MATURITY = "stated_maturity"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class TransactionEvent:
    """An event that occurred (or was simulated) on a given date.

    Attributes:
        event_type: Category.
        event_date: Date of occurrence.
        period: Payment period in which it was recognised.
        description: Free text.
        source_section: Indenture provision that defines the event, if any.
        data: Event-specific details (e.g. failing test values).
    """

    event_type: EventType
    event_date: date
    period: int
    description: str = ""
    source_section: str | None = None
    data: dict[str, Any] = field(default_factory=dict)


__all__ = ["EventType", "TransactionEvent"]
