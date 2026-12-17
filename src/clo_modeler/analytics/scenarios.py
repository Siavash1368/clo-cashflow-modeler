"""Running a deal across many scenarios and comparing outcomes."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from clo_modeler.analytics.tranche_analytics import TrancheAnalytics
from clo_modeler.core.results import SimulationResult
from clo_modeler.engine.runner import SimulationRunner


def scenario_metrics(result: SimulationResult) -> dict[str, Any]:
    """Deal-level scenario statistics (defaults, losses, diversion, equity cash)."""
    frame = result.to_frame()
    first_fail = next((p.period for p in result.periods if p.coverage_failures()), None)
    begin_par = result.periods[0].collateral.get("beginning_par", 0.0) if result.periods else 0.0
    return {
        "scenario": result.scenario_name,
        "periods": result.n_periods,
        "final_payment_date": result.periods[-1].payment_date if result.periods else None,
        "cumulative_defaults": float(
            frame.get("collateral.defaults", pd.Series(dtype=float)).sum()
        ),
        "cumulative_default_pct": float(
            frame.get("collateral.defaults", pd.Series(dtype=float)).sum()
        )
        / begin_par
        if begin_par
        else float("nan"),
        "cumulative_realized_loss": float(
            frame.get("collateral.realized_losses", pd.Series(dtype=float)).sum()
        ),
        "cumulative_diverted_interest": float(frame["diverted_interest"].sum()),
        "first_coverage_failure_period": first_fail,
        "subordinated_distributions": float(frame["subordinated_distributions"].sum()),
        "events_of_default": sum("event_of_default" in e for e in frame["events"]),
        "validation_passed": result.validation_passed(),
    }


class ScenarioRunner:
    """Runs one deal across several scenario configs and tabulates results.

    Responsibility boundary: orchestrates many ``engine.SimulationRunner`` runs;
    contains no cash flow logic of its own. Every run starts from a freshly
    built initial state, so scenarios are independent.
    """

    def __init__(
        self,
        deal_config_path: Path,
        scenario_paths: Sequence[Path],
        collateral_path: Path | None = None,
    ) -> None:
        self.deal_config_path = Path(deal_config_path)
        self.scenario_paths = [Path(p) for p in scenario_paths]
        self.collateral_path = collateral_path

    def run_all(self) -> dict[str, SimulationResult]:
        """Run every scenario; return results keyed by scenario name."""
        results: dict[str, SimulationResult] = {}
        for path in self.scenario_paths:
            runner = SimulationRunner(self.deal_config_path, path, self.collateral_path)
            result = runner.run()
            results[result.scenario_name] = result
        return results

    @staticmethod
    def summary_table(results: dict[str, SimulationResult], price: float = 1.0) -> pd.DataFrame:
        """Tranche metrics by scenario (WAL, IRR, DM, loss, first shortfall)."""
        rows = []
        for name, result in results.items():
            for tid in result.tranche_ids:
                summary = TrancheAnalytics(result, tid).summary(price)
                rows.append({"scenario": name, **summary})
        return pd.DataFrame(rows)

    @staticmethod
    def deal_table(results: dict[str, SimulationResult]) -> pd.DataFrame:
        """Deal-level comparison (defaults, losses, diversion, equity cash)."""
        return pd.DataFrame([scenario_metrics(r) for r in results.values()])


__all__ = ["ScenarioRunner", "scenario_metrics"]
