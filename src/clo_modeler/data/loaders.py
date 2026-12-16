"""Loading loan-level collateral data into domain objects."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.provenance import VerificationStatus
from clo_modeler.exceptions import not_implemented


class CollateralDataLoader:
    """Reads a collateral schedule (loan tape) and builds a ``CollateralPool``.

    No authentic loan-level schedule for MFIC Bethesda CLO 2 has been obtained.
    The loader therefore requires the caller to declare the provenance of the
    file; synthetic or proxy data can never be labelled as verified
    transaction-level data.

    Attributes:
        path: CSV / XLSX file.
        provenance: VERIFIED, PROXY or SYNTHETIC.
    """

    def __init__(self, path: Path, provenance: VerificationStatus) -> None:
        self.path = Path(path)
        self.provenance = provenance

    def read(self) -> pd.DataFrame:
        """Read the raw file into a DataFrame with standardised column names. Phase 2.

        Dependency: column schema in docs/DATA_DICTIONARY.md.
        """
        raise not_implemented("CollateralDataLoader.read", phase=2, dependency="Loan tape schema")

    def validate(self, frame: pd.DataFrame) -> list[str]:
        """Return data-quality issues (missing fields, bad ranges, duplicates). Phase 2."""
        raise not_implemented("CollateralDataLoader.validate", phase=2)

    def to_pool(self, frame: pd.DataFrame) -> CollateralPool:
        """Build ``Loan`` objects and a ``CollateralPool`` from a validated frame. Phase 2."""
        raise not_implemented("CollateralDataLoader.to_pool", phase=2)


__all__ = ["CollateralDataLoader"]
