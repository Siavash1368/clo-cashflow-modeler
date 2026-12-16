"""Immutable, deal-level contractual terms.

:class:`DealTerms` holds what the indenture fixes at closing: identity, key
dates, payment frequency and the ordered tranche terms. It never changes during
a simulation; anything that evolves belongs in
:class:`clo_modeler.core.state.TransactionState`.

Every field defaults to ``None`` meaning **TBD / not yet verified**. A field must
only be populated with a value read from the indenture, and its source recorded
in ``sources`` (key = field name). See docs/TRANSACTION_SPECIFICATION.md.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from datetime import date
from itertools import pairwise
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from clo_modeler.core.conventions import DEFAULT_CURRENCY
from clo_modeler.core.provenance import SourceReference
from clo_modeler.exceptions import UnverifiedTermError, not_implemented

if TYPE_CHECKING:
    from clo_modeler.data.config import DealConfig
    from clo_modeler.liabilities.tranche import TrancheTerms


def _empty_sources() -> Mapping[str, SourceReference]:
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class DealTerms:
    """Contractual terms of one CLO transaction (immutable).

    Attributes:
        deal_id: Short internal identifier (e.g. ``"mfic_bethesda_clo_2"``).
        issuer_name: Legal name of the issuer. Indenture: cover page / preamble.
        closing_date: Closing date. Indenture: definition of "Closing Date".
        currency: Deal currency (ISO 4217).
        first_payment_date: First Payment Date. TBD.
        payment_frequency_months: Months between Payment Dates. TBD.
        reinvestment_period_end: Last day of the Reinvestment Period. TBD.
        non_call_period_end: End of the Non-Call Period. TBD.
        stated_maturity: Stated Maturity of the notes. TBD.
        tranches: Tranche terms in order of seniority (most senior first).
        sources: Mapping from field name to :class:`SourceReference`.

    State ownership: none — immutable reference data.
    """

    deal_id: str
    issuer_name: str
    closing_date: date | None = None
    currency: str = DEFAULT_CURRENCY
    first_payment_date: date | None = None
    payment_frequency_months: int | None = None
    reinvestment_period_end: date | None = None
    non_call_period_end: date | None = None
    stated_maturity: date | None = None
    tranches: tuple[TrancheTerms, ...] = ()
    sources: Mapping[str, SourceReference] = field(default_factory=_empty_sources)

    def __post_init__(self) -> None:
        """Structural checks only (no financial judgement)."""
        if not self.deal_id.strip():
            raise ValueError("deal_id must be non-empty")
        if not self.issuer_name.strip():
            raise ValueError("issuer_name must be non-empty")
        if self.payment_frequency_months is not None and self.payment_frequency_months <= 0:
            raise ValueError("payment_frequency_months must be positive when set")
        ordered = [
            ("closing_date", self.closing_date),
            ("first_payment_date", self.first_payment_date),
            ("stated_maturity", self.stated_maturity),
        ]
        known = [(n, d) for n, d in ordered if d is not None]
        for (n1, d1), (n2, d2) in pairwise(known):
            if d1 >= d2:
                raise ValueError(f"{n1} ({d1}) must precede {n2} ({d2})")
        names = [t.tranche_id for t in self.tranches]
        if len(names) != len(set(names)):
            raise ValueError("tranche_id values must be unique")
        unknown = set(self.sources) - {f.name for f in fields(self)}
        if unknown:
            raise ValueError(f"sources reference unknown fields: {sorted(unknown)}")
        # Freeze the mapping so the dataclass is truly immutable.
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))

    # ------------------------------------------------------------------ helpers
    def unverified_fields(self) -> list[str]:
        """List term fields that are still ``None`` (TBD).

        Purpose: development checklist for Phase 1.
        Inputs: none. Output: field names. State mutation: none.
        """
        skip = {"sources", "tranches"}
        return [
            f.name for f in fields(self) if f.name not in skip and getattr(self, f.name) is None
        ]

    def require(self, field_name: str) -> Any:
        """Return a term, raising :class:`UnverifiedTermError` if it is still TBD.

        Financial code must use this rather than reading optional fields directly,
        so a missing contractual term can never be silently replaced by a default.
        """
        value = getattr(self, field_name)
        if value is None:
            raise UnverifiedTermError(
                f"DealTerms.{field_name} is TBD; verify it in the indenture "
                "(docs/TRANSACTION_SPECIFICATION.md) before using it."
            )
        return value

    @classmethod
    def from_config(cls, config: DealConfig) -> DealTerms:
        """Build terms from a validated deal configuration.

        Purpose: map the Pydantic-validated YAML (configs/deals/*.yaml) onto the
        immutable domain object. Inputs: :class:`DealConfig`. Output: ``DealTerms``.
        State mutation: none. Contractual dependency: the config schema itself is
        finalised in Phase 1 after reading the indenture.
        """
        raise not_implemented(
            "DealTerms.from_config",
            phase=1,
            dependency="Final deal-config schema derived from the verified indenture",
        )


__all__ = ["DealTerms"]
