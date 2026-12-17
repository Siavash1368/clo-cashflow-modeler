"""Command-line interface.

Examples (from the repository root)::

    python -m clo_modeler run --deal configs/deals/mfic_bethesda_clo_2.yaml \
        --scenario configs/scenarios/base.yaml
    python -m clo_modeler demo                 # all scenarios, both deals, reports/
    python -m clo_modeler validate --deal configs/deals/mfic_bethesda_clo_2.yaml
    python -m clo_modeler extract --document data/raw/indentures/SRC-001_mfic-ex4_1.htm \
        --deal configs/deals/mfic_bethesda_clo_2.yaml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

DEFAULT_DEALS = (
    "configs/deals/mfic_bethesda_clo_2.yaml",
    "configs/deals/illustrative_bsl_clo.yaml",
)
DETERMINISTIC_SCENARIOS = (
    "base",
    "high_default",
    "low_recovery",
    "delayed_recovery",
    "high_prepay",
    "rates_up",
    "rates_down",
    "severe_combined",
    "early_rp_end",
    "optional_call",
)


def _fmt_m(value: float) -> str:
    return f"{value / 1e6:,.2f}m"


def cmd_run(args: argparse.Namespace) -> int:
    """Run one deal x one scenario and write tables."""
    from clo_modeler.analytics import ReportGenerator, TrancheAnalytics
    from clo_modeler.engine import SimulationRunner

    runner = SimulationRunner(Path(args.deal), Path(args.scenario))
    result = runner.run(args.max_periods)
    reports = ReportGenerator(Path(args.out))
    reports.cashflow_report(result)
    reports.compliance_report(result)
    reports.validation_report(result)
    frame = result.to_frame()
    print(
        f"Deal: {result.deal_id} ({result.metadata['model_type']})  "
        f"Scenario: {result.scenario_name}"
    )
    print(
        f"Collateral: {result.metadata['collateral_provenance'].upper()} — "
        f"{result.metadata['collateral_description']}"
    )
    print(f"Periods: {result.n_periods}  final Payment Date: {result.periods[-1].payment_date}")
    print(
        f"Interest proceeds {_fmt_m(frame['interest_proceeds'].sum())}  principal proceeds "
        f"{_fmt_m(frame['principal_proceeds'].sum())}  diverted interest "
        f"{_fmt_m(frame['diverted_interest'].sum())}"
    )
    print("Tranche     WAL(y)   IRR@par   loss")
    for tid in result.tranche_ids:
        s = TrancheAnalytics(result, tid).summary()
        wal = "" if s["wal_years"] != s["wal_years"] else f"{s['wal_years']:.2f}"
        loss = "" if s["principal_loss"] != s["principal_loss"] else f"{s['principal_loss']:.2%}"
        print(f"  {tid:<8} {wal:>7}  {s['irr']:>8.2%}  {loss:>6}")
    ok = result.validation_passed()
    print(f"Validation (cash conservation, roll-forwards, signs): {'PASSED' if ok else 'FAILED'}")
    print(f"Tables written under {Path(args.out).resolve()}")
    return 0 if ok else 1


def cmd_demo(args: argparse.Namespace) -> int:
    """Run every deterministic scenario for both deals and build reports."""
    from clo_modeler.analytics import ReportGenerator, ScenarioRunner
    from clo_modeler.core.terms import DealTerms
    from clo_modeler.data.config import load_deal_config
    from clo_modeler.validation import ContractualValidator

    out = Path(args.out)
    generator = ReportGenerator(out)
    all_ok = True
    for deal in args.deals:
        paths = [Path(f"configs/scenarios/{name}.yaml") for name in DETERMINISTIC_SCENARIOS]
        results = ScenarioRunner(Path(deal), paths).run_all()
        config = load_deal_config(Path(deal))
        terms = DealTerms.from_config(config)
        focus = [terms.secured_tranches[0].tranche_id, terms.secured_tranches[-1].tranche_id]
        report = generator.scenario_report(results, focus_tranches=focus, title=config.deal_name)
        validator = ContractualValidator()
        checks = validator.check_source_coverage(config) + validator.check_capital_structure(terms)
        for result in results.values():
            checks += validator.check_simulation_behaviour(result, terms)
        failed = [c for c in checks if c.passed is False]
        financial_ok = all(r.validation_passed() for r in results.values())
        all_ok &= financial_ok and not failed
        deal_table = ScenarioRunner.deal_table(results)
        print(f"\n=== {config.deal_name} [{config.model_type}] ===")
        print(
            deal_table[
                [
                    "scenario",
                    "periods",
                    "cumulative_default_pct",
                    "cumulative_diverted_interest",
                    "subordinated_distributions",
                    "validation_passed",
                ]
            ].to_string(index=False)
        )
        print(
            f"financial validation: {'PASSED' if financial_ok else 'FAILED'}; "
            f"contractual checks: {len(checks) - len(failed)}/{len(checks)} passed"
        )
        for c in failed:
            print(f"  FAILED {c.name}: {c.detail}")
        print(f"report: {report.resolve()}")
    return 0 if all_ok else 1


def cmd_validate(args: argparse.Namespace) -> int:
    """Contractual configuration checks plus a base-case behavioural check."""
    from clo_modeler.core.terms import DealTerms
    from clo_modeler.data.config import load_deal_config
    from clo_modeler.engine import SimulationRunner
    from clo_modeler.validation import ContractualValidator

    config = load_deal_config(Path(args.deal))
    terms = DealTerms.from_config(config)
    validator = ContractualValidator()
    checks = validator.check_source_coverage(config) + validator.check_capital_structure(terms)
    for name, rules in (
        ("interest", terms.interest_rules),
        ("principal", terms.principal_rules),
        ("enforcement", terms.enforcement_rules),
    ):
        checks += validator.check_waterfall_definition(rules, terms, name)
    result = SimulationRunner(Path(args.deal), Path(args.scenario)).run()
    checks += validator.check_simulation_behaviour(result, terms)
    for c in checks:
        print(f"[{'PASS' if c.passed else 'FAIL'}] {c.name}: {c.detail}")
    print(
        f"TBD contractual fields: {len(config.tbd_fields())}; populated by status: "
        f"{config.status_counts()}; unresolved provisions: {len(terms.unresolved_provisions)}"
    )
    return 0 if all(c.passed is not False for c in checks) else 1


def cmd_extract(args: argparse.Namespace) -> int:
    """Run the extraction pipeline on a local filing and compare with a config."""
    from clo_modeler.data.config import load_deal_config
    from clo_modeler.extraction import ExtractionPipeline, HTMLDocumentParser

    parser = HTMLDocumentParser(Path(args.document), args.document_id)
    pipeline = ExtractionPipeline(parser)
    pipeline.run()
    paths = pipeline.export(Path(args.out), f"{args.document_id}_extracted_fields")
    comparison = pipeline.compare_with_config(load_deal_config(Path(args.deal)))
    print(comparison[["field", "extracted", "configured", "status"]].to_string(index=False))
    print(comparison["status"].value_counts().to_string())
    print("exported:", ", ".join(str(p) for p in paths))
    return 0 if not (comparison["status"] == "MISMATCH").any() else 1


def build_parser() -> argparse.ArgumentParser:
    """Argument parser for ``python -m clo_modeler``."""
    parser = argparse.ArgumentParser(prog="clo_modeler", description="CLO cash flow modeler")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run one deal under one scenario")
    run.add_argument("--deal", default=DEFAULT_DEALS[0])
    run.add_argument("--scenario", default="configs/scenarios/base.yaml")
    run.add_argument("--out", default="reports")
    run.add_argument("--max-periods", type=int, default=None)
    run.set_defaults(func=cmd_run)

    demo = sub.add_parser("demo", help="run all scenarios for both deals and build reports")
    demo.add_argument("--deals", nargs="+", default=list(DEFAULT_DEALS))
    demo.add_argument("--out", default="reports")
    demo.set_defaults(func=cmd_demo)

    val = sub.add_parser("validate", help="contractual and behavioural checks")
    val.add_argument("--deal", default=DEFAULT_DEALS[0])
    val.add_argument("--scenario", default="configs/scenarios/base.yaml")
    val.set_defaults(func=cmd_validate)

    ext = sub.add_parser("extract", help="extract terms from a local SEC filing")
    ext.add_argument("--document", default="data/raw/indentures/SRC-001_mfic-ex4_1.htm")
    ext.add_argument("--document-id", default="SRC-001")
    ext.add_argument("--deal", default=DEFAULT_DEALS[0])
    ext.add_argument("--out", default="data/extracted")
    ext.set_defaults(func=cmd_extract)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
