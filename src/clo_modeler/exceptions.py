"""Exception hierarchy for clo_modeler.

All package-specific errors derive from :class:`CLOModelerError` so callers can
catch them as a group. Unimplemented financial logic raises
:class:`FinancialLogicNotImplementedError`, which is *also* a
``NotImplementedError`` so standard tooling recognises it.
"""

from __future__ import annotations


class CLOModelerError(Exception):
    """Base class for every error raised by clo_modeler."""


class ConfigurationError(CLOModelerError):
    """A deal or scenario configuration file is missing, unreadable or invalid."""


class UnverifiedTermError(CLOModelerError):
    """A calculation required a contractual term that has not been verified.

    Raised instead of silently substituting a default when a field is still
    ``None`` / TBD in :class:`clo_modeler.core.terms.DealTerms` or a tranche or
    loan term object.
    """


class MissingAssumptionError(CLOModelerError):
    """A scenario assumption required by a calculation has not been chosen.

    Scenario assumptions are analyst choices (docs/ASSUMPTIONS.md); they are
    never defaulted silently.
    """


class UnsupportedContractualFeatureError(CLOModelerError):
    """A contractual provision is known to exist but is not modeled.

    Raised instead of approximating an unverified or unsupported clause in a
    transaction-specific run.
    """


class StateIntegrityError(CLOModelerError):
    """Mutable transaction state violates a structural invariant (e.g. duplicate IDs)."""


class CashConservationError(CLOModelerError):
    """Cash in does not equal cash out plus retained cash within tolerance."""


class ReconciliationError(CLOModelerError):
    """Model output cannot be reconciled with a reference source (e.g. trustee report)."""


class DataExtractionError(CLOModelerError):
    """A document could not be parsed or a field could not be extracted."""


class FinancialLogicNotImplementedError(CLOModelerError, NotImplementedError):
    """Financial logic that is intentionally not yet implemented.

    The message always names the component, the development phase in which it is
    scheduled, and the contractual dependency that must be resolved first, so that
    a caller never mistakes a placeholder for a result.
    """


def not_implemented(
    component: str,
    *,
    phase: int,
    dependency: str = "TBD — see docs/TRANSACTION_SPECIFICATION.md",
) -> FinancialLogicNotImplementedError:
    """Build an informative :class:`FinancialLogicNotImplementedError`.

    Usage::

        raise not_implemented("Loan.accrue_interest", phase=2,
                              dependency="Day count and reference-rate definition")

    Args:
        component: ``Class.method`` being called.
        phase: Roadmap phase (docs/DEVELOPMENT_ROADMAP.md) that delivers it.
        dependency: Contractual provision or data that must be verified first.

    Returns:
        The exception instance (the caller raises it, keeping tracebacks clear).
    """
    return FinancialLogicNotImplementedError(
        f"{component} is NOT STARTED (scheduled for roadmap Phase {phase}). "
        f"Unresolved dependency: {dependency}. "
        "See docs/METHOD_REGISTRY.md."
    )


__all__ = [
    "CLOModelerError",
    "CashConservationError",
    "ConfigurationError",
    "DataExtractionError",
    "FinancialLogicNotImplementedError",
    "MissingAssumptionError",
    "ReconciliationError",
    "StateIntegrityError",
    "UnsupportedContractualFeatureError",
    "UnverifiedTermError",
    "not_implemented",
]
