"""Running a deal across many scenarios and comparing outcomes."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from clo_modeler.core.results import SimulationResult
from clo_modeler.exceptions import not_implemented


class ScenarioRunner:
    """Runs one deal across several scenario configs and tabulates results.

    Responsibility boundary: orchestrates many ``engine.SimulationRunner`` runs;
    contains no cash flow logic of its own.
    """

    def __init__(self, deal_config_path: Path, scenario_paths: Sequence[Path]) -> None:
        self.deal_config_path = Path(deal_config_path)
        self.scenario_paths = [Path(p) for p in scenario_paths]

    def run_all(self) -> dict[str, SimulationResult]:
        """Run every scenario; return results keyed by scenario name. Phase 10."""
        raise not_implemented("ScenarioRunner.run_all", phase=10, dependency="SimulationRunner")

    def summary_table(self, results: dict[str, SimulationResult]) -> pd.DataFrame:
        """Tranche metrics by scenario (WAL, yield, loss, first OC breach). Phase 10."""
        raise not_implemented("ScenarioRunner.summary_table", phase=10)


__all__ = ["ScenarioRunner"]
