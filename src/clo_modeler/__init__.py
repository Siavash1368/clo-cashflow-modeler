"""clo_modeler — document-driven CLO cash flow modeling (under development).

Educational, independent portfolio project modeling MFIC Bethesda CLO 2 LLC.
It is not affiliated with, and does not reproduce, any proprietary software.

Status: repository infrastructure only. Substantive financial methods raise
:class:`clo_modeler.exceptions.FinancialLogicNotImplementedError` (a subclass of
``NotImplementedError``) until they are implemented and validated.

Subpackages are imported explicitly by callers (``from clo_modeler.collateral
import Loan``); nothing heavy is imported at package import time.
"""

from __future__ import annotations

__version__ = "0.0.1"

SUBPACKAGES: tuple[str, ...] = (
    "core",
    "collateral",
    "liabilities",
    "compliance",
    "coverage",
    "waterfall",
    "lifecycle",
    "engine",
    "extraction",
    "data",
    "validation",
    "analytics",
)

__all__ = ["SUBPACKAGES", "__version__"]
