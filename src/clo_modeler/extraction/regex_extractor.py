"""Deterministic, pattern-based extraction of defined terms and numeric fields."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from clo_modeler.exceptions import not_implemented


@dataclass(frozen=True, slots=True)
class ExtractedField:
    """One field pulled from a document, with provenance.

    Attributes:
        name: Target field (e.g. ``"reinvestment_period_end"``).
        raw_text: Exact matched text.
        value: Parsed value (``None`` if parsing failed).
        document_id: Source register id.
        section: Section in which it was found.
        method: ``"regex"``, ``"table"``, ``"ai"`` or ``"manual"``.
        confidence: 1.0 for deterministic matches; lower for heuristic/AI.
    """

    name: str
    raw_text: str
    value: object | None
    document_id: str
    section: str | None = None
    method: str = "regex"
    confidence: float = 1.0


class RegexExtractor:
    """Applies named regular expressions to document text.

    Attributes:
        patterns: Field name -> regex pattern. Empty until written against the
            actual indenture wording in Phase 9.

    Extracted values are *candidates*: they must be confirmed by
    ``ContractualValidator`` before populating configuration.
    """

    def __init__(self, patterns: Mapping[str, str] | None = None) -> None:
        self.patterns: dict[str, str] = dict(patterns or {})

    def extract(self, text: str, document_id: str) -> list[ExtractedField]:
        """Run every pattern over ``text``. Phase 9."""
        raise not_implemented("RegexExtractor.extract", phase=9, dependency="Indenture wording")

    def extract_defined_terms(self, text: str) -> dict[str, str]:
        """Map each quoted defined term ("Term" means ...) to its definition text. Phase 9."""
        raise not_implemented("RegexExtractor.extract_defined_terms", phase=9)


__all__ = ["ExtractedField", "RegexExtractor"]
