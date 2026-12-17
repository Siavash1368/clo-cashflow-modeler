"""clo_modeler — document-driven CLO cash flow modeling.

Independent portfolio project modeling MFIC Bethesda CLO 2 LLC from its public
indenture (contract terms verified; collateral synthetic). It is not affiliated
with, and does not reproduce, any proprietary software.

Entry points: ``python -m clo_modeler {run,demo,validate,extract}``;
:class:`clo_modeler.engine.SimulationRunner`; ``engine.step(state, terms, scenario)``.

Subpackages are imported explicitly by callers (``from clo_modeler.collateral
import Loan``); nothing heavy is imported at package import time.
"""

from __future__ import annotations

__version__ = "0.1.0"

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
