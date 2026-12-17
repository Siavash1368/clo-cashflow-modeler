"""Source tracking for contractual terms and data points.

Every populated contractual value should be traceable to a document and section
(see docs/SOURCE_REGISTER.md). :class:`SourceReference` is the lightweight
record that carries that link alongside the value.

The categories distinguished throughout the project are:

* VERIFIED — read directly from a registered primary document and section;
* UNVERIFIED — supplied (e.g. by extraction or a secondary source) but not checked;
* PROXY — sponsor-level or market proxy, never transaction-level data;
* SYNTHETIC — generated for testing / demonstration;
* ASSUMPTION — analyst modeling choice recorded in docs/ASSUMPTIONS.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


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

    @property
    def is_verified(self) -> bool:
        """``True`` only for values read from a primary document section."""
        return self.status is VerificationStatus.VERIFIED

    def label(self) -> str:
        """Short human-readable citation, e.g. ``"SRC-001 §2.3 [verified]"``."""
        section = f" {self.section}" if self.section else ""
        return f"{self.document_id}{section} [{self.status.value}]"

    @classmethod
    def from_sourced(cls, sourced: Any, default_document: str = "UNSPECIFIED") -> SourceReference:
        """Build from a configuration ``Sourced`` wrapper (duck-typed).

        ``sourced`` must expose ``source``, ``section``, ``status`` and ``note``
        (see :class:`clo_modeler.data.config.Sourced`). The configuration layer
        is not imported here to keep ``core`` free of upward dependencies.
        """
        return cls(
            document_id=(sourced.source or default_document),
            section=sourced.section,
            status=VerificationStatus(sourced.status),
            note=sourced.note,
        )


__all__ = ["SourceReference", "VerificationStatus"]
