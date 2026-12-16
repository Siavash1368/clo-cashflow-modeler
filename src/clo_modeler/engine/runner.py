"""Builds an engine and initial state from configuration and runs one scenario."""

from __future__ import annotations

from pathlib import Path

from clo_modeler.core.results import SimulationResult
from clo_modeler.exceptions import not_implemented


class SimulationRunner:
    """Wires configuration files into domain objects and executes ``CLOEngine.run``.

    Responsibility boundary: one deal × one scenario. Running many scenarios and
    comparing them is ``analytics.ScenarioRunner``.

    State ownership: none.
    """

    def __init__(self, deal_config_path: Path, scenario_config_path: Path) -> None:
        self.deal_config_path = Path(deal_config_path)
        self.scenario_config_path = Path(scenario_config_path)

    def build(self) -> None:
        """Load configs and construct DealTerms, initial TransactionState and CLOEngine.

        State mutation: stores built objects on the runner. Phase 7.
        """
        raise not_implemented(
            "SimulationRunner.build", phase=7, dependency="DealTerms.from_config; collateral data"
        )

    def run(self) -> SimulationResult:
        """Execute the simulation and attach run metadata. Phase 7."""
        raise not_implemented("SimulationRunner.run", phase=7, dependency="CLOEngine.run")


__all__ = ["SimulationRunner"]
