"""Optional AI-assisted extraction interface (no provider configured).

This is an interface placeholder only. No LLM SDK is installed and no external
service is called. If implemented later, AI-extracted values must always be
treated as unverified candidates and confirmed against the source text.
"""

from __future__ import annotations

from clo_modeler.exceptions import not_implemented
from clo_modeler.extraction.regex_extractor import ExtractedField


class AIExtractor:
    """Provider-agnostic interface for model-assisted field extraction.

    Attributes:
        provider: Name of a configured provider, or ``None`` (default: disabled).

    Design constraints (for Phase 9):
    - never the sole source of a contractual value;
    - every output carries the quoted source span and ``method="ai"``;
    - deterministic extractors are tried first.
    """

    def __init__(self, provider: str | None = None) -> None:
        self.provider = provider

    @property
    def enabled(self) -> bool:
        """Whether a provider has been configured."""
        return self.provider is not None

    def extract(self, text: str, fields: list[str], document_id: str) -> list[ExtractedField]:
        """Propose values for ``fields`` from ``text``. Not implemented; no provider."""
        raise not_implemented(
            "AIExtractor.extract", phase=9, dependency="Decision on whether to use an AI provider"
        )


__all__ = ["AIExtractor"]
