"""Immutable, deal-level contractual terms.

:class:`DealTerms` holds what the indenture fixes at closing: identity, key
dates, payment frequency and the ordered tranche terms. It never changes during
a simulation; anything that evolves belongs in
:class:`clo_modeler.core.state.TransactionState`.

Optional contractual fields default to ``None`` meaning TBD / not yet verified.
Contractual values should be populated from the indenture, with their sources
recorded in ``sources`` (key = field name).

See docs/TRANSACTION_SPECIFICATION.md.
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
from clo_modeler.exceptions import UnverifiedTermError

if TYPE_CHECKING:
    from clo_modeler.data.config import DealConfig
    from clo_modeler.liabilities.tranche import TrancheTerms


def _empty_sources() -> Mapping[str, SourceReference]:
    """Create an empty, read-only source mapping."""
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class DealTerms:
    """Contractual terms of one CLO transaction (immutable).

    Attributes:
        deal_id: Short internal identifier
            (e.g. ``"mfic_bethesda_clo_2"``).
        issuer_name: Legal name of the issuer.
            Indenture: cover page / preamble.
        closing_date: Closing date.
            Indenture: definition of "Closing Date".
        currency: Deal currency (ISO 4217).
        first_payment_date: First contractual Payment Date.
        payment_frequency_months: Months between Payment Dates.
        reinvestment_period_end: Last day of the Reinvestment Period.
        non_call_period_end: End of the Non-Call Period.
        stated_maturity: Stated Maturity of the notes.
        tranches: Tranche terms in order of seniority
            (most senior first).
        sources: Mapping from field name to :class:`SourceReference`.

    State ownership: none — immutable reference data.
    """

    # -------------------------------------------------- Transaction identity

    deal_id: str
    issuer_name: str

    # ---------------------------------------------------- Contractual terms

    closing_date: date | None = None
    currency: str = DEFAULT_CURRENCY
    first_payment_date: date | None = None
    payment_frequency_months: int | None = None
    reinvestment_period_end: date | None = None
    non_call_period_end: date | None = None
    stated_maturity: date | None = None

    # ----------------------------------------------------- Capital structure

    tranches: tuple[TrancheTerms, ...] = ()

    # ----------------------------------------------------- Source provenance

    sources: Mapping[str, SourceReference] = field(
        default_factory=_empty_sources
    )

    # ------------------------------------------------ Structural validation

    def __post_init__(self) -> None:
        """Structural checks only (no financial judgement).

        Validates transaction identifiers, payment frequency,
        chronological ordering, tranche uniqueness and source mappings.

        State mutation: initialization only.
        """

        if not self.deal_id.strip():
            raise ValueError("deal_id must be non-empty")

        if not self.issuer_name.strip():
            raise ValueError("issuer_name must be non-empty")

        if (
            self.payment_frequency_months is not None
            and self.payment_frequency_months <= 0
        ):
            raise ValueError(
                "payment_frequency_months must be positive when set"
            )

        # Validate chronological ordering of known contractual dates.

        ordered = [
            ("closing_date", self.closing_date),
            ("first_payment_date", self.first_payment_date),
            ("stated_maturity", self.stated_maturity),
        ]

        known = [
            (name, value)
            for name, value in ordered
            if value is not None
        ]

        for (n1, d1), (n2, d2) in pairwise(known):
            if d1 >= d2:
                raise ValueError(
                    f"{n1} ({d1}) must precede {n2} ({d2})"
                )

        # Convert the tranche collection to an immutable tuple.

        object.__setattr__(
            self,
            "tranches",
            tuple(self.tranches),
        )

        # Validate unique tranche identifiers.

        names = [t.tranche_id for t in self.tranches]

        if len(names) != len(set(names)):
            raise ValueError("tranche_id values must be unique")

        # Validate source mapping keys.

        valid_fields = {f.name for f in fields(self)}

        unknown = set(self.sources) - valid_fields

        if unknown:
            raise ValueError(
                f"sources reference unknown fields: {sorted(unknown)}"
            )

        # Freeze the source mapping to prevent subsequent modification.

        object.__setattr__(
            self,
            "sources",
            MappingProxyType(dict(self.sources)),
        )

    # -------------------------------------------------------------- Helpers

    def unverified_fields(self) -> list[str]:
        """List term fields that are still ``None`` (TBD).

        Purpose:
            Development checklist for contractual data completion.

        Inputs:
            None.

        Returns:
            Names of contractual fields whose values remain missing.

        Note:
            This checks missing values, not independent source verification.

        State mutation:
            None.
        """

        skip = {"sources", "tranches"}

        return [
            f.name
            for f in fields(self)
            if f.name not in skip
            and getattr(self, f.name) is None
        ]

    def require(self, field_name: str) -> Any:
        """Return a term, raising UnverifiedTermError if still TBD.

        Financial code should use this method rather than reading
        optional contractual fields directly.

        Inputs:
            field_name: Name of the required contractual field.

        Returns:
            The populated contractual value.

        Raises:
            AttributeError: If the requested field does not exist.
            UnverifiedTermError: If the requested value is None.

        State mutation:
            None.
        """

        valid_fields = {f.name for f in fields(self)}

        if field_name not in valid_fields:
            raise AttributeError(
                f"DealTerms has no contractual field '{field_name}'"
            )

        value = getattr(self, field_name)

        if value is None:
            raise UnverifiedTermError(
                f"DealTerms.{field_name} is TBD; "
                "verify it in the indenture "
                "(docs/TRANSACTION_SPECIFICATION.md) before using it."
            )

        return value

    # ----------------------------------------------- Alternative constructor

    @classmethod
    def from_config(cls, config: DealConfig) -> DealTerms:
        """Build immutable terms from a validated deal configuration.

        Purpose:
            Map a Pydantic-validated deal configuration onto the
            immutable contractual domain object.

        Inputs:
            config: Validated DealConfig instance.

        Returns:
            DealTerms: Initialized contractual terms.

        Contractual dependency:
            DealConfig must supply domain-compatible contractual
            values, tranche terms and source references.

        State mutation:
            None.
        """

        return cls(
            deal_id=config.deal_id,
            issuer_name=config.issuer_name,
            closing_date=config.closing_date,
            currency=config.currency,
            first_payment_date=config.first_payment_date,
            payment_frequency_months=config.payment_frequency_months,
            reinvestment_period_end=config.reinvestment_period_end,
            non_call_period_end=config.non_call_period_end,
            stated_maturity=config.stated_maturity,
            tranches=tuple(config.tranches),
            sources=config.sources,
        )


__all__ = ["DealTerms"]
