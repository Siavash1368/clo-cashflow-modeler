"""Transparent Monte Carlo extension (stochastic whole-loan defaults).

Each path re-runs the deterministic engine with ``default_mode="stochastic"``
and a path-specific seed (``base_seed + path``): every loan defaults in a
period with the MDR-converted probability. Results are reproducible for a
given ``base_seed`` and number of paths. Convergence is reported as the
running mean and its standard error for each statistic.

This is an illustrative extension: defaults are independent across loans
(no correlation / factor model), so tail outcomes are understated relative to
correlated-default models (A-026).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from clo_modeler.analytics.tranche_analytics import TrancheAnalytics
from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.core.terms import DealTerms
from clo_modeler.engine.clo_engine import CLOEngine
from clo_modeler.engine.runner import build_initial_state


@dataclass(slots=True)
class MonteCarloResult:
    """Per-path statistics and convergence diagnostics."""

    paths: pd.DataFrame
    convergence: pd.DataFrame
    metadata: dict[str, object] = field(default_factory=dict)

    def summary(self) -> pd.DataFrame:
        """Mean, standard deviation, standard error and percentiles per statistic."""
        stats = self.paths.drop(columns=["path"])
        n = len(stats)
        out = pd.DataFrame(
            {
                "mean": stats.mean(),
                "std": stats.std(ddof=1),
                "std_error": stats.std(ddof=1) / math.sqrt(max(n, 1)),
                "p05": stats.quantile(0.05),
                "p50": stats.quantile(0.50),
                "p95": stats.quantile(0.95),
            }
        )
        return out


class MonteCarloRunner:
    """Runs ``n_paths`` stochastic-default simulations of one deal."""

    def __init__(
        self,
        terms: DealTerms,
        pool: CollateralPool,
        scenario: ScenarioAssumptions,
        engine: CLOEngine | None = None,
    ) -> None:
        self.terms = terms
        self.pool = pool
        self.scenario = scenario.with_overrides(default_mode="stochastic")
        self.engine = engine or CLOEngine.from_terms(terms)

    def run(self, n_paths: int = 100, base_seed: int = 1) -> MonteCarloResult:
        """Simulate ``n_paths`` paths; collect loss, deferral and equity statistics."""
        rows = []
        junior = self.terms.secured_tranches[-1].tranche_id
        senior = self.terms.secured_tranches[0].tranche_id
        sub = (
            self.terms.subordinated_tranches[0].tranche_id
            if self.terms.subordinated_tranches
            else None
        )
        for path in range(n_paths):
            scenario = self.scenario.with_overrides(seed=base_seed + path, name=f"mc_{path}")
            state = build_initial_state(self.terms, self.pool.copy())
            result = self.engine.run(state, self.terms, scenario)
            frame = result.to_frame()
            begin = result.periods[0].collateral["beginning_par"]
            row = {
                "path": path,
                "cumulative_default_pct": frame["collateral.defaults"].sum() / begin,
                "diverted_interest": frame["diverted_interest"].sum(),
                f"loss_{junior}": TrancheAnalytics(result, junior).principal_loss(),
                f"loss_{senior}": TrancheAnalytics(result, senior).principal_loss(),
                f"deferred_{junior}": TrancheAnalytics(result, junior).total_deferred_interest(),
            }
            if sub:
                irr = TrancheAnalytics(result, sub).irr(1.0)
                row[f"irr_{sub}"] = irr.value
            rows.append(row)
        paths = pd.DataFrame(rows)
        conv = []
        for col in paths.columns.drop("path"):
            values = paths[col].to_numpy(float)
            for k in range(2, len(values) + 1):
                sample = values[:k][~np.isnan(values[:k])]
                if len(sample) < 2:
                    continue
                conv.append(
                    {
                        "statistic": col,
                        "n": k,
                        "running_mean": float(sample.mean()),
                        "std_error": float(sample.std(ddof=1) / math.sqrt(len(sample))),
                    }
                )
        return MonteCarloResult(
            paths=paths,
            convergence=pd.DataFrame(conv),
            metadata={"n_paths": n_paths, "base_seed": base_seed, "scenario": self.scenario.name},
        )


__all__ = ["MonteCarloResult", "MonteCarloRunner"]
