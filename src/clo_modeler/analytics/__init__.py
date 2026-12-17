"""Analytics: tranche metrics, multi-scenario runs, Monte Carlo and reporting."""

from clo_modeler.analytics.monte_carlo import MonteCarloResult, MonteCarloRunner
from clo_modeler.analytics.reporting import ReportGenerator
from clo_modeler.analytics.scenarios import ScenarioRunner, scenario_metrics
from clo_modeler.analytics.tranche_analytics import SolverResult, TrancheAnalytics

__all__ = [
    "MonteCarloResult",
    "MonteCarloRunner",
    "ReportGenerator",
    "ScenarioRunner",
    "SolverResult",
    "TrancheAnalytics",
    "scenario_metrics",
]
