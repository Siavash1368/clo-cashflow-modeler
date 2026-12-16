"""Core domain objects: deal terms, transaction state, scenarios and results.

Dependency rule: ``core`` imports nothing from other clo_modeler subpackages at
runtime (only under ``TYPE_CHECKING``), so every other subpackage may import it.
"""

from clo_modeler.core.conventions import (
    BasisPoints,
    DayCountConvention,
    Money,
    Rate,
    RateType,
    Ratio,
    bps_to_decimal,
    decimal_to_bps,
    percent_to_decimal,
)
from clo_modeler.core.provenance import SourceReference, VerificationStatus
from clo_modeler.core.results import CheckOutcome, PeriodCashflows, SimulationResult
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.core.state import TransactionState
from clo_modeler.core.terms import DealTerms

__all__ = [
    "BasisPoints",
    "CheckOutcome",
    "DayCountConvention",
    "DealTerms",
    "Money",
    "PeriodCashflows",
    "Rate",
    "RateType",
    "Ratio",
    "ScenarioAssumptions",
    "SimulationResult",
    "SourceReference",
    "TransactionState",
    "VerificationStatus",
    "bps_to_decimal",
    "decimal_to_bps",
    "percent_to_decimal",
]
