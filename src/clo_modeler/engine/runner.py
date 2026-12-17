"""Builds an engine and initial state from configuration and runs one scenario."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from clo_modeler import __version__
from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.provenance import VerificationStatus
from clo_modeler.core.results import SimulationResult
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.core.state import TransactionState
from clo_modeler.core.terms import DealTerms
from clo_modeler.data.config import DealConfig, load_deal_config, load_scenario_config
from clo_modeler.data.loaders import CollateralDataLoader
from clo_modeler.engine.clo_engine import CLOEngine
from clo_modeler.exceptions import ConfigurationError
from clo_modeler.liabilities.accounts import TransactionAccounts
from clo_modeler.liabilities.capital_structure import CapitalStructure
from clo_modeler.liabilities.tranche import Tranche


def sha256_file(path: Path) -> str:
    """SHA-256 hex digest of a file (configuration provenance)."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_initial_state(terms: DealTerms, pool: CollateralPool) -> TransactionState:
    """Closing-date state: original note balances, the pool, empty accounts."""
    tranches = [Tranche(t) for t in terms.tranches]
    return TransactionState(
        as_of_date=terms.require("closing_date"),
        period=0,
        pool=pool,
        capital_structure=CapitalStructure(tranches),
        accounts=TransactionAccounts(),
        in_reinvestment_period=True,
    )


def repo_root_for(config_path: Path) -> Path:
    """Repository root inferred from ``configs/deals/<file>.yaml``."""
    path = Path(config_path).resolve()
    for parent in path.parents:
        if (parent / "pyproject.toml").is_file():
            return parent
    return path.parent


class SimulationRunner:
    """Wires configuration files into domain objects and executes ``CLOEngine.run``.

    Responsibility boundary: one deal x one scenario. Running many scenarios and
    comparing them is ``analytics.ScenarioRunner``.

    Attributes (after :meth:`build`): ``config``, ``terms``, ``scenario``,
    ``pool``, ``initial_state``, ``engine``.

    State ownership: none (built objects are stored for inspection).
    """

    def __init__(
        self,
        deal_config_path: Path,
        scenario_config_path: Path,
        collateral_path: Path | None = None,
    ) -> None:
        self.deal_config_path = Path(deal_config_path)
        self.scenario_config_path = Path(scenario_config_path)
        self.collateral_path = Path(collateral_path) if collateral_path else None
        self.config: DealConfig | None = None
        self.terms: DealTerms | None = None
        self.scenario: ScenarioAssumptions | None = None
        self.pool: CollateralPool | None = None
        self.initial_state: TransactionState | None = None
        self.engine: CLOEngine | None = None

    def build(self) -> None:
        """Load configs and construct DealTerms, initial TransactionState and CLOEngine.

        Raises :class:`UnverifiedTermError` if the terms are not executable
        (e.g. a transaction-specific clause without a verified section).
        State mutation: stores built objects on the runner.
        """
        self.config = load_deal_config(self.deal_config_path)
        self.terms = DealTerms.from_config(self.config)
        self.terms.assert_executable()
        scenario_cfg = load_scenario_config(self.scenario_config_path)
        self.scenario = scenario_cfg.to_assumptions(n_periods=len(self.terms.payment_dates()))
        path = self.collateral_path
        if path is None:
            if not self.config.collateral.path:
                raise ConfigurationError("no collateral file configured")
            path = repo_root_for(self.deal_config_path) / self.config.collateral.path
        self.collateral_path = path
        provenance = VerificationStatus(self.config.collateral.provenance)
        self.pool = CollateralDataLoader(path, provenance).load()
        self.initial_state = build_initial_state(self.terms, self.pool)
        self.engine = CLOEngine.from_terms(self.terms)

    def run(self, max_periods: int | None = None) -> SimulationResult:
        """Execute the simulation and attach run metadata."""
        if self.engine is None:
            self.build()
        assert self.engine and self.terms and self.scenario and self.initial_state and self.config
        result = self.engine.run(self.initial_state, self.terms, self.scenario, max_periods)
        meta: dict[str, Any] = {
            "package_version": __version__,
            "run_timestamp_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "deal_config": self.deal_config_path.name,
            "deal_config_sha256": sha256_file(self.deal_config_path),
            "scenario_config": self.scenario_config_path.name,
            "scenario_config_sha256": sha256_file(self.scenario_config_path),
            "collateral_file": self.collateral_path.name if self.collateral_path else None,
            "collateral_provenance": self.config.collateral.provenance,
            "collateral_description": self.config.collateral.description,
            "model_type": self.terms.model_type,
            "unresolved_provisions": len(self.terms.unresolved_provisions),
        }
        result.metadata.update(meta)
        return result


__all__ = ["SimulationRunner", "build_initial_state", "repo_root_for", "sha256_file"]
