"""Point-in-time, versioned snapshots of a transaction's data."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from clo_modeler.exceptions import not_implemented


@dataclass(slots=True)
class TransactionSnapshot:
    """A versioned record of a transaction's data as of a reporting date.

    Purpose: preserve exactly which collateral, balances and test results were
    used at each update (e.g. monthly trustee report), so that projections can
    be reproduced and changes between dates explained.

    Attributes:
        deal_id: Deal identifier.
        as_of_date: Reporting / determination date.
        source_ids: Source register ids the snapshot was built from.
        created_at: When the snapshot was created.
        payload: Serialisable content (collateral, tranche balances, tests).
        content_hash: Hash of ``payload`` for change detection.
    """

    deal_id: str
    as_of_date: date
    source_ids: list[str] = field(default_factory=list)
    created_at: datetime | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    content_hash: str | None = None

    def save(self, directory: Path) -> Path:
        """Persist to ``data/processed`` (format TBD: Parquet/DuckDB). Phase 9."""
        raise not_implemented("TransactionSnapshot.save", phase=9, dependency="Storage format")

    @classmethod
    def load(cls, path: Path) -> TransactionSnapshot:
        """Load a saved snapshot. Phase 9."""
        raise not_implemented("TransactionSnapshot.load", phase=9, dependency="Storage format")

    def diff(self, other: TransactionSnapshot) -> dict[str, Any]:
        """Field-level differences between two snapshots. Phase 9."""
        raise not_implemented("TransactionSnapshot.diff", phase=9)


__all__ = ["TransactionSnapshot"]
