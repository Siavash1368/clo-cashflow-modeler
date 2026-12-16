"""Source tracking for contractual terms and data points.

Every populated contractual value should be traceable to a document and section
(see docs/SOURCE_REGISTER.md). :class:`SourceReference` is the lightweight
record that carries that link alongside the value.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class VerificationStatus(StrEnum):
    """How far a value has been checked against its primary source."""

    UNVERIFIED = "unverified"
    """Value supplied (e.g. by the user or a secondary source) but not checked."""
    VERIFIED = "verified"
    """Value read directly from the cited primary document and section."""
    PROXY = "proxy"
    """Value is a sponsor-level or market proxy, not transaction-level data."""
    SYNTHETIC = "synthetic"
    """Value was generated for testing or teaching; not real data."""
    ASSUMPTION = "assumption"
    """Modeling assumption; recorded in docs/ASSUMPTIONS.md."""


@dataclass(frozen=True, slots=True)
class SourceReference:
    """Pointer from a value to the document that justifies it.

    Attributes:
        document_id: Identifier in docs/SOURCE_REGISTER.md (e.g. ``"SRC-001"``).
        section: Section / article reference in that document (e.g. ``"Section 11.1(a)(i)"``).
        page: Optional page number for PDF sources.
        status: Verification status of the value.
        note: Free-text clarification.
    """

    document_id: str
    section: str | None = None
    page: int | None = None
    status: VerificationStatus = VerificationStatus.UNVERIFIED
    note: str | None = None

    def __post_init__(self) -> None:
        if not self.document_id.strip():
            raise ValueError("SourceReference.document_id must be non-empty")
        if self.status is VerificationStatus.VERIFIED and not self.section:
            raise ValueError("A VERIFIED SourceReference must cite a section")


__all__ = ["SourceReference", "VerificationStatus"]
