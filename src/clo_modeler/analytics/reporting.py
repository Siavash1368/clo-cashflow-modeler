"""Report generation (tables, charts, Markdown/HTML) into the reports/ folder.

Charts are static PNGs (matplotlib, Agg backend) styled for a light surface:
fixed categorical slot order, a single-hue ramp for ordinal data (seniority),
2px lines, thin recessive grid, one y-axis per chart, legends for >= 2 series
and the scenario / data-provenance label in every subtitle.
"""

from __future__ import annotations

import contextlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from clo_modeler import __version__
from clo_modeler.analytics.scenarios import ScenarioRunner
from clo_modeler.core.results import SimulationResult

SERIES = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
"""Categorical slots in fixed order (reference palette, light mode)."""
SENIORITY_RAMP = ("#0b3d7a", "#1559a8", "#257de0", "#5c9ce8", "#93bdf0", "#c6dcf7", "#e3eefb")
"""Single-hue blue ramp, dark (senior) -> light (junior), for ordinal tranche order."""
TEXT, TEXT_2, GRID, THRESHOLD = "#191919", "#666666", "#e6e6e6", "#666666"


def _plt() -> Any:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.edgecolor": GRID,
            "axes.labelcolor": TEXT_2,
            "axes.titlecolor": TEXT,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "xtick.color": TEXT_2,
            "ytick.color": TEXT_2,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "legend.frameon": False,
            "legend.fontsize": 8,
            "lines.linewidth": 2.0,
            "figure.dpi": 110,
            "savefig.bbox": "tight",
        }
    )
    return plt


def _millions(ax: Any) -> None:
    from matplotlib.ticker import FuncFormatter

    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1e6:,.0f}"))


def _title(ax: Any, title: str, subtitle: str) -> None:
    ax.set_title(title, loc="left", pad=18)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=8, color=TEXT_2)


def _md_table(frame: pd.DataFrame) -> str:
    """GitHub-flavoured Markdown table (no optional dependency)."""
    header = "| " + " | ".join(str(c) for c in frame.columns) + " |"
    rule = "|" + "|".join("---" for _ in frame.columns) + "|"
    body = [
        "| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |"
        for row in frame.itertuples(index=False)
    ]
    return "\n".join([header, rule, *body])


def _label(result: SimulationResult) -> str:
    prov = result.metadata.get("collateral_provenance", "synthetic")
    return f"{result.deal_id} | scenario: {result.scenario_name} | collateral: {prov.upper()}"


class ReportGenerator:
    """Writes cash flow, compliance, scenario and validation reports.

    Every report carries a header stating data provenance (verified contract
    terms vs synthetic collateral vs assumptions) and the package version.

    Attributes:
        output_dir: Root output directory (default ``reports/``).
    """

    def __init__(self, output_dir: Path = Path("reports")) -> None:
        self.output_dir = Path(output_dir)

    def _dir(self, *parts: str) -> Path:
        path = self.output_dir.joinpath(*parts)
        path.mkdir(parents=True, exist_ok=True)
        return path

    # ----------------------------------------------------------------- tables
    def cashflow_report(self, result: SimulationResult) -> Path:
        """Period, tranche and waterfall-trace tables (CSV; Parquet if available)."""
        out = self._dir("cashflows")
        stem = f"{result.deal_id}__{result.scenario_name}"
        result.to_frame().to_csv(out / f"{stem}__periods.csv", index=False)
        tranche = result.tranche_cashflows()
        tranche.to_csv(out / f"{stem}__tranches.csv", index=False)
        result.trace_frame().to_csv(out / f"{stem}__waterfall_trace.csv", index=False)
        with contextlib.suppress(ImportError, ValueError):  # optional pyarrow
            tranche.to_parquet(out / f"{stem}__tranches.parquet", index=False)
        return out / f"{stem}__periods.csv"

    def compliance_report(self, result: SimulationResult) -> Path:
        """Coverage and portfolio test results by period (CSV)."""
        out = self._dir("compliance")
        stem = f"{result.deal_id}__{result.scenario_name}"
        result.coverage_frame().to_csv(out / f"{stem}__coverage.csv", index=False)
        rows = [
            {"period": p.period, "payment_date": p.payment_date, **c.as_dict()}
            for p in result.periods
            for c in p.compliance_tests
        ]
        pd.DataFrame(rows).to_csv(out / f"{stem}__portfolio_tests.csv", index=False)
        return out / f"{stem}__coverage.csv"

    def validation_report(self, result: SimulationResult) -> Path:
        """Per-period model-internal validation checks (CSV)."""
        out = self._dir("reconciliation")
        path = out / f"{result.deal_id}__{result.scenario_name}__validation.csv"
        result.validation_frame().to_csv(path, index=False)
        return path

    # ----------------------------------------------------------------- charts
    def chart_capital_structure(self, result: SimulationResult, path: Path) -> Path:
        """Horizontal stacked bar of original balances by class (seniority ramp)."""
        plt = _plt()
        fig, ax = plt.subplots(figsize=(8, 2.4))
        left = 0.0
        total = sum(result.original_balances.values())
        for i, tid in enumerate(result.tranche_ids):
            bal = result.original_balances[tid]
            color = SENIORITY_RAMP[min(i, len(SENIORITY_RAMP) - 1)]
            ax.barh(0, bal, left=left, color=color, edgecolor="white", linewidth=2, height=0.5)
            text_color = "white" if i < 3 else TEXT
            if bal / total > 0.035:
                ax.text(
                    left + bal / 2,
                    0,
                    f"{tid}\n{bal / 1e6:,.1f}",
                    ha="center",
                    va="center",
                    fontsize=8,
                    color=text_color,
                )
            left += bal
        ax.set_yticks([])
        ax.set_axisbelow(True)
        ax.set_xlabel("Original principal (USD millions)")
        from matplotlib.ticker import FuncFormatter

        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1e6:,.0f}"))
        ax.grid(axis="y", visible=False)
        _title(
            ax,
            "Capital structure",
            f"{result.deal_id} | original balances by class (senior -> junior)",
        )
        fig.savefig(path)
        plt.close(fig)
        return path

    def chart_collateral(self, result: SimulationResult, path: Path) -> Path:
        """Performing and defaulted collateral par over time."""
        plt = _plt()
        frame = result.to_frame()
        fig, ax = plt.subplots(figsize=(8, 3.6))
        ax.plot(
            frame["payment_date"],
            frame["collateral.ending_par"],
            color=SERIES[0],
            label="Performing par",
        )
        ax.plot(
            frame["payment_date"],
            frame["collateral.ending_defaulted_par"],
            color=SERIES[1],
            label="Defaulted par awaiting recovery",
        )
        ax.set_ylabel("USD millions")
        _millions(ax)
        ax.legend(loc="upper right")
        _title(ax, "Collateral balance evolution", _label(result))
        fig.savefig(path)
        plt.close(fig)
        return path

    def chart_tranche_balances(self, result: SimulationResult, path: Path) -> Path:
        """Stacked area of secured note balances (seniority ramp)."""
        plt = _plt()
        frame = result.to_frame()
        secured = [t for t in result.tranche_ids if t not in result.subordinated_ids]
        fig, ax = plt.subplots(figsize=(8, 3.6))
        ax.stackplot(
            frame["payment_date"],
            [frame[f"balance.{t}"] for t in secured],
            labels=[f"Class {t}" for t in secured],
            colors=SENIORITY_RAMP[: len(secured)],
            edgecolor="white",
            linewidth=0.8,
        )
        ax.set_ylabel("USD millions")
        _millions(ax)
        ax.legend(loc="upper right", ncol=3)
        _title(ax, "Secured note balances", _label(result))
        fig.savefig(path)
        plt.close(fig)
        return path

    def chart_cash_distributions(self, result: SimulationResult, path: Path) -> Path:
        """Per-period uses of cash: note interest, note principal, subordinated, fees."""
        plt = _plt()
        frame = result.to_frame()
        fig, ax = plt.subplots(figsize=(8, 3.6))
        bottom = pd.Series(0.0, index=frame.index)
        width = 70
        for i, (col, label) in enumerate(
            (
                ("note_interest_paid", "Note interest"),
                ("note_principal_paid", "Note principal"),
                ("subordinated_distributions", "Subordinated distributions"),
                ("fees_paid", "Fees & expenses"),
            )
        ):
            ax.bar(
                frame["payment_date"],
                frame[col],
                bottom=bottom,
                width=width,
                color=SERIES[i],
                label=label,
                edgecolor="white",
                linewidth=0.5,
            )
            bottom = bottom + frame[col]
        ax.set_ylabel("USD millions per Payment Date")
        _millions(ax)
        ax.legend(loc="upper right", ncol=2)
        _title(ax, "Distribution of cash by Payment Date", _label(result))
        fig.savefig(path)
        plt.close(fig)
        return path

    def chart_coverage(self, result: SimulationResult, kind: str, path: Path) -> Path:
        """OC or IC ratios versus their thresholds (dashed)."""
        plt = _plt()
        cov = result.coverage_frame()
        cov = cov[cov["data.kind"] == kind] if "data.kind" in cov else cov.iloc[0:0]
        fig, ax = plt.subplots(figsize=(8, 3.6))
        for i, (name, grp) in enumerate(cov.groupby("name", sort=False)):
            grp = grp[grp["value"].apply(lambda v: v is not None and v < 1e6)]
            color = SERIES[i % len(SERIES)]
            ax.plot(grp["payment_date"], grp["value"] * 100, color=color, label=name)
            if grp["threshold"].notna().any():
                ax.axhline(
                    float(grp["threshold"].iloc[0]) * 100,
                    color=color,
                    linestyle="--",
                    linewidth=1.0,
                    alpha=0.8,
                )
        ax.set_ylabel("Ratio (%)")
        if kind == "IC":
            ax.set_ylim(0, min(max(ax.get_ylim()[1], 150), 600))
        else:
            ax.set_ylim(80, min(max(ax.get_ylim()[1], 150), 250))
        ax.legend(loc="upper left", ncol=3)
        label = "Overcollateralization" if kind == "OC" else "Interest coverage"
        _title(ax, f"{label} ratios vs required levels (dashed)", _label(result))
        fig.savefig(path)
        plt.close(fig)
        return path

    def chart_scenario_diversion(self, results: dict[str, SimulationResult], path: Path) -> Path:
        """Cumulative interest diverted by coverage-test failures, by scenario."""
        plt = _plt()
        deal = ScenarioRunner.deal_table(results)
        fig, ax = plt.subplots(figsize=(8, 3.6))
        ax.barh(deal["scenario"], deal["cumulative_diverted_interest"], color=SERIES[0], height=0.6)
        from matplotlib.ticker import FuncFormatter

        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1e6:,.0f}"))
        ax.set_xlabel("Cumulative Interest Proceeds diverted (USD millions)")
        ax.invert_yaxis()
        ax.grid(axis="y", visible=False)
        deal_id = next(iter(results.values())).deal_id
        _title(
            ax,
            "Cash diversion under stress",
            f"{deal_id} | synthetic collateral | analytical scenarios",
        )
        fig.savefig(path)
        plt.close(fig)
        return path

    def chart_scenario_balances(
        self, results: dict[str, SimulationResult], tranche_id: str, path: Path
    ) -> Path:
        """One tranche's balance across scenarios (base vs stressed)."""
        plt = _plt()
        fig, ax = plt.subplots(figsize=(8, 3.6))
        for i, (name, result) in enumerate(results.items()):
            frame = result.to_frame()
            ax.plot(
                frame["payment_date"],
                frame[f"balance.{tranche_id}"],
                color=SERIES[i % len(SERIES)],
                label=name,
            )
        ax.set_ylabel("USD millions")
        _millions(ax)
        ax.legend(loc="upper right", ncol=2)
        deal_id = next(iter(results.values())).deal_id
        _title(
            ax, f"Class {tranche_id} balance: base vs stressed", f"{deal_id} | synthetic collateral"
        )
        fig.savefig(path)
        plt.close(fig)
        return path

    # ----------------------------------------------------------- composites
    def scenario_report(
        self,
        results: dict[str, SimulationResult],
        *,
        focus_tranches: Sequence[str] = (),
        base: str = "base",
        title: str | None = None,
    ) -> Path:
        """Cross-scenario comparison: CSV tables, charts and a Markdown + HTML report."""
        deal_id = next(iter(results.values())).deal_id
        out = self._dir("scenarios", deal_id)
        charts = self._dir("figures", deal_id)
        summary = ScenarioRunner.summary_table(results)
        deal = ScenarioRunner.deal_table(results)
        summary.to_csv(out / "tranche_summary.csv", index=False)
        deal.to_csv(out / "deal_summary.csv", index=False)
        base_result = results.get(base) or next(iter(results.values()))
        for result in results.values():
            self.cashflow_report(result)
            self.compliance_report(result)
            self.validation_report(result)
        figs = {
            "capital_structure": self.chart_capital_structure(
                base_result, charts / "capital_structure.png"
            ),
            "collateral": self.chart_collateral(base_result, charts / "collateral_balance.png"),
            "tranches": self.chart_tranche_balances(base_result, charts / "tranche_balances.png"),
            "cash": self.chart_cash_distributions(base_result, charts / "cash_distributions.png"),
            "oc": self.chart_coverage(base_result, "OC", charts / "oc_ratios_base.png"),
            "ic": self.chart_coverage(base_result, "IC", charts / "ic_ratios_base.png"),
            "diversion": self.chart_scenario_diversion(results, charts / "scenario_diversion.png"),
        }
        stressed = [n for n in results if "severe" in n] or list(results)[-1:]
        if stressed:
            sres = results[stressed[0]]
            figs["oc_stress"] = self.chart_coverage(sres, "OC", charts / "oc_ratios_stress.png")
            figs["cash_stress"] = self.chart_cash_distributions(
                sres, charts / "cash_distributions_stress.png"
            )
        for tid in focus_tranches:
            figs[f"bal_{tid}"] = self.chart_scenario_balances(
                results, tid, charts / f"scenario_balance_{tid}.png"
            )
        md = self._markdown(results, summary, deal, figs, title or deal_id, out)
        md_path = out / "REPORT.md"
        md_path.write_text(md, encoding="utf-8")
        (out / "REPORT.html").write_text(
            self._html(md_path, summary, deal, figs, title or deal_id), encoding="utf-8"
        )
        return md_path

    @staticmethod
    def _fmt_summary(summary: pd.DataFrame) -> pd.DataFrame:
        cols = [
            "scenario",
            "tranche_id",
            "wal_years",
            "irr",
            "discount_margin",
            "principal_loss",
            "deferred_interest",
            "first_shortfall_date",
            "redemption_date",
        ]
        table = summary[cols].copy()
        table["wal_years"] = table["wal_years"].map(lambda v: "" if pd.isna(v) else f"{v:.2f}")
        table["irr"] = table["irr"].map(lambda v: "n/a" if pd.isna(v) else f"{v:.2%}")
        table["discount_margin"] = table["discount_margin"].map(
            lambda v: "" if pd.isna(v) else f"{v * 1e4:.0f} bp"
        )
        table["principal_loss"] = table["principal_loss"].map(
            lambda v: "" if pd.isna(v) else f"{v:.2%}"
        )
        table["deferred_interest"] = table["deferred_interest"].map(lambda v: f"{v / 1e6:,.2f}m")
        return table

    @staticmethod
    def _fmt_deal(deal: pd.DataFrame) -> pd.DataFrame:
        table = deal.copy()
        for col in (
            "cumulative_defaults",
            "cumulative_realized_loss",
            "cumulative_diverted_interest",
            "subordinated_distributions",
        ):
            table[col] = table[col].map(lambda v: f"{v / 1e6:,.1f}m")
        table["cumulative_default_pct"] = table["cumulative_default_pct"].map(lambda v: f"{v:.1%}")
        table["first_coverage_failure_period"] = table["first_coverage_failure_period"].map(
            lambda v: "" if pd.isna(v) else str(int(v))
        )
        return table

    def _markdown(
        self,
        results: dict[str, SimulationResult],
        summary: pd.DataFrame,
        deal: pd.DataFrame,
        figs: dict[str, Path],
        title: str,
        out: Path,
    ) -> str:
        first = next(iter(results.values()))
        rel = {
            k: Path("..", "..", "figures", first.deal_id, v.name).as_posix()
            for k, v in figs.items()
        }
        lines = [
            f"# Scenario report — {title}",
            "",
            f"*Generated by clo_modeler {__version__}. Model type: "
            f"`{first.metadata.get('model_type')}`. Collateral: "
            f"**{str(first.metadata.get('collateral_provenance', 'synthetic')).upper()}** — "
            f"{first.metadata.get('collateral_description', '')} Scenario inputs are analytical "
            "assumptions, not forecasts, historical data or rating-agency stresses.*",
            "",
            "## Capital structure and collateral (base case)",
            f"![Capital structure]({rel['capital_structure']})",
            f"![Collateral]({rel['collateral']})",
            f"![Tranche balances]({rel['tranches']})",
            f"![Cash distributions]({rel['cash']})",
            "",
            "## Coverage tests (base case)",
            f"![OC]({rel['oc']})",
            f"![IC]({rel['ic']})",
            "",
            "## Scenario comparison — deal level",
            _md_table(self._fmt_deal(deal)),
            "",
            f"![Diversion]({rel['diversion']})",
        ]
        if "oc_stress" in rel:
            lines += [f"![OC stress]({rel['oc_stress']})", f"![Cash stress]({rel['cash_stress']})"]
        lines += [
            "",
            "## Scenario comparison — tranche level (price = par)",
            _md_table(self._fmt_summary(summary)),
            "",
        ]
        for key, path in rel.items():
            if key.startswith("bal_"):
                lines.append(f"![{key}]({path})")
        lines += [
            "",
            "## Validation",
            "Every period of every run is checked for cash conservation, collateral and "
            "defaulted-par roll-forwards, note roll-forwards, non-negative balances and "
            "no overpayment (`FinancialValidator`). These are internal-consistency checks; "
            "they do not establish agreement with trustee reports or a third-party model.",
            "",
            "| scenario | periods | all validation checks passed |",
            "|---|---|---|",
        ]
        for name, result in results.items():
            lines.append(f"| {name} | {result.n_periods} | {result.validation_passed()} |")
        return "\n".join(lines) + "\n"

    def _html(
        self,
        md_path: Path,
        summary: pd.DataFrame,
        deal: pd.DataFrame,
        figs: dict[str, Path],
        title: str,
    ) -> str:
        first_imgs = "".join(
            f'<figure><img src="../../figures/{md_path.parent.name}/{p.name}" alt="{k}"></figure>'
            for k, p in figs.items()
        )
        style = (
            "body{font-family:Segoe UI,Helvetica,Arial,sans-serif;color:#191919;max-width:1000px;"
            "margin:2rem auto;padding:0 1rem}"
            "table{border-collapse:collapse;font-size:12px;margin:1rem 0}"
            "td,th{border-bottom:1px solid #e6e6e6;padding:4px 8px;text-align:right}"
            "th{color:#666}img{max-width:100%}figure{margin:1rem 0}.note{color:#666;font-size:13px}"
        )
        return (
            f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title>"
            f"<style>{style}</style></head><body><h1>Scenario report — {title}</h1>"
            "<p class='note'>Synthetic collateral; analytical scenario assumptions. "
            "See REPORT.md for the full narrative.</p>"
            f"<h2>Deal level</h2>{self._fmt_deal(deal).to_html(index=False)}"
            f"<h2>Tranche level</h2>{self._fmt_summary(summary).to_html(index=False)}"
            f"<h2>Charts</h2>{first_imgs}</body></html>"
        )


__all__ = ["SENIORITY_RAMP", "SERIES", "ReportGenerator"]
