"""Report generation (tables, charts, workbooks) into the git-ignored reports/ folder."""

from __future__ import annotations

from pathlib import Path

from clo_modeler.core.results import SimulationResult
from clo_modeler.exceptions import not_implemented


class ReportGenerator:
    """Writes cash flow, compliance, reconciliation and scenario reports.

    Requires the optional ``reporting`` / ``data`` groups for charts and Excel.
    Every report carries a header stating data provenance (verified / proxy /
    synthetic) and the package version.

    Attributes:
        output_dir: Root output directory (default ``reports/``).
    """

    def __init__(self, output_dir: Path = Path("reports")) -> None:
        self.output_dir = Path(output_dir)

    def cashflow_report(self, result: SimulationResult) -> Path:
        """Tranche-level cash flow table (CSV/XLSX). Phase 10."""
        raise not_implemented("ReportGenerator.cashflow_report", phase=10)

    def compliance_report(self, result: SimulationResult) -> Path:
        """Coverage and portfolio test results by period. Phase 10."""
        raise not_implemented("ReportGenerator.compliance_report", phase=10)

    def scenario_report(self, results: dict[str, SimulationResult]) -> Path:
        """Cross-scenario comparison with charts. Phase 10."""
        raise not_implemented("ReportGenerator.scenario_report", phase=10)


__all__ = ["ReportGenerator"]
