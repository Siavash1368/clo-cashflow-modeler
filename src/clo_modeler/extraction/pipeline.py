"""End-to-end extraction pipeline with a human-review gate.

Steps: load document -> parse text, sections and tables -> extract candidate
terms (regex + capital-structure table, optional AI) -> normalise -> compare
with the configured deal terms -> flag ambiguous / conflicting values ->
export structured outputs (CSV, Parquet) -> apply reviewer decisions.

Only a reviewer's ``approve`` decision can turn an extracted candidate into a
``verified`` configuration value; confidence alone never does.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from clo_modeler.data.config import DealConfig, Sourced
from clo_modeler.extraction.ai_extractor import AIExtractor
from clo_modeler.extraction.html_parser import HTMLDocumentParser
from clo_modeler.extraction.normalize import parse_money, parse_spread_bps, parse_yes_no
from clo_modeler.extraction.regex_extractor import ExtractedField, RegexExtractor


@dataclass(frozen=True, slots=True)
class ReviewDecision:
    """A reviewer's decision on one extracted field."""

    field_name: str
    decision: str  # "approve" | "reject" | "correct"
    reviewer: str
    corrected_value: Any = None
    section: str | None = None
    comment: str = ""

    def __post_init__(self) -> None:
        if self.decision not in {"approve", "reject", "correct"}:
            raise ValueError("decision must be approve, reject or correct")


def extract_capital_structure(parser: HTMLDocumentParser) -> list[ExtractedField]:
    """Extract class balances, spreads and deferrability from the Section 2.3 table."""
    table = parser.find_table("Initial Principal Amount", "Interest Rate")
    if table is None:
        return [
            ExtractedField(
                "capital_structure",
                "",
                None,
                parser.document_id,
                "Section 2.3",
                "table",
                0.0,
                note="capital structure table not found",
            )
        ]
    rows = {str(r[0]).split("(")[0].strip(): list(r[1:]) for r in table.itertuples(index=False)}
    classes = [c.replace(" Notes", "").replace("Class ", "").strip() for c in rows["Designation"]]
    out: list[ExtractedField] = []
    for i, cls in enumerate(classes):
        tid = "SUB" if cls.startswith("Subordinated") else cls
        bal_text = rows["Initial Principal Amount"][i]
        out.append(
            ExtractedField(
                f"tranche.{tid}.original_balance",
                bal_text,
                parse_money(bal_text),
                parser.document_id,
                "Section 2.3",
                "table",
            )
        )
        rate_text = rows["Interest Rate"][i]
        if "Benchmark" in rate_text:
            out.append(
                ExtractedField(
                    f"tranche.{tid}.spread_bps",
                    rate_text,
                    parse_spread_bps(rate_text),
                    parser.document_id,
                    "Section 2.3",
                    "table",
                )
            )
        defer_text = rows.get("Interest Deferrable", [""] * len(classes))[i]
        if defer_text in {"Yes", "No"}:
            out.append(
                ExtractedField(
                    f"tranche.{tid}.is_deferrable",
                    defer_text,
                    parse_yes_no(defer_text),
                    parser.document_id,
                    "Section 2.3",
                    "table",
                )
            )
    return out


def _config_value(config: DealConfig, name: str) -> Any:
    """Configured value for an extracted field name (``None`` if not mapped)."""
    dates = config.dates
    direct = {
        "closing_date": dates.get("closing_date"),
        "non_call_period_end": dates.get("non_call_period_end"),
        "payment_day": dates.get("payment_day"),
        "determination_offset_business_days": dates.get("determination_offset_business_days"),
        "target_initial_par": config.collateral_terms.get("target_initial_par"),
        "ccc_excess_threshold": config.collateral_terms.get("ccc_excess_threshold"),
        "admin_expense_cap_bps": config.fees.get("admin_expense_cap_bps"),
        "admin_expense_cap_fixed_annual": config.fees.get("admin_expense_cap_fixed_annual"),
        "eod_par_ratio": config.event_of_default.threshold if config.event_of_default else None,
    }
    if name in direct:
        item = direct[name]
        return None if item is None else item.value
    month_fields = {
        "stated_maturity_month": "stated_maturity",
        "reinvestment_period_end_month": "reinvestment_period_end",
        "first_payment_month": "first_payment_date",
    }
    if name in month_fields:
        item = dates.get(month_fields[name])
        value = None if item is None else item.value
        return (value.year, value.month) if isinstance(value, date) else None
    if name in {"required_oc_ratios", "required_ic_ratios"}:
        kind = "oc" if "oc" in name else "ic"
        return {t.group: t.threshold.value for t in getattr(config.coverage_tests, kind)}
    if name == "senior_management_fee_rate":
        item = config.fees.get("senior_management_fee_bps")
        return None if item is None else item.value / 10_000
    if name.startswith("tranche."):
        _, tid, attr = name.split(".")
        tranche = next((t for t in config.tranches if t.tranche_id == tid), None)
        return None if tranche is None else getattr(tranche, attr).value
    return None


def _equal(a: Any, b: Any) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) < 1e-9
        except (TypeError, ValueError):
            return False
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, tuple):
        return tuple(a) == b
    if a == b:
        return True
    return str(a) == str(b)  # e.g. ISO date string from a JSON (AI) response


class ExtractionPipeline:
    """Runs extraction on one document and reconciles it with a deal config.

    Attributes:
        parser: Document parser.
        regex: Deterministic extractor.
        ai: Optional AI extractor (never required).
    """

    def __init__(
        self,
        parser: HTMLDocumentParser,
        regex: RegexExtractor | None = None,
        ai: AIExtractor | None = None,
    ) -> None:
        self.parser = parser
        self.regex = regex or RegexExtractor()
        self.ai = ai
        self.fields: list[ExtractedField] = []

    def run(self, ai_fields: Iterable[str] = ()) -> list[ExtractedField]:
        """Extract candidates (regex + table, then optional AI fields)."""
        text = self.parser.flat_text()
        self.fields = self.regex.extract(text, self.parser.document_id)
        self.fields += extract_capital_structure(self.parser)
        ai_fields = list(ai_fields)
        if ai_fields and self.ai is not None and self.ai.enabled:
            self.fields += self.ai.extract(text, ai_fields, self.parser.document_id)
        return self.fields

    def to_frame(self) -> pd.DataFrame:
        """Extracted candidates as a DataFrame (values stringified for portability)."""
        frame = pd.DataFrame([f.as_dict() for f in self.fields])
        if not frame.empty:
            frame["value"] = frame["value"].map(lambda v: "" if v is None else str(v))
        return frame

    def compare_with_config(self, config: DealConfig) -> pd.DataFrame:
        """Field-by-field comparison with the config.

        Status: match / MISMATCH / not_in_config / not_extracted / ambiguous.
        """
        rows = []
        for f in self.fields:
            configured = _config_value(config, f.name)
            if f.value is None:
                status = "not_extracted"
            elif f.candidates:
                status = "ambiguous"
            elif configured is None:
                status = "not_in_config"
            else:
                status = "match" if _equal(f.value, configured) else "MISMATCH"
            rows.append(
                {
                    "field": f.name,
                    "extracted": str(f.value),
                    "configured": str(configured),
                    "status": status,
                    "method": f.method,
                    "confidence": f.confidence,
                    "section": f.section,
                    "evidence": f.raw_text[:120],
                }
            )
        return pd.DataFrame(rows)

    def export(self, directory: Path, stem: str) -> list[Path]:
        """Write candidates to CSV (and Parquet when available)."""
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        frame = self.to_frame()
        paths = [directory / f"{stem}.csv"]
        frame.to_csv(paths[0], index=False)
        try:
            frame.to_parquet(directory / f"{stem}.parquet", index=False)
            paths.append(directory / f"{stem}.parquet")
        except (ImportError, ValueError):  # pragma: no cover
            pass
        return paths

    def apply_reviews(self, decisions: Iterable[ReviewDecision]) -> dict[str, Sourced]:
        """Turn reviewer-approved candidates into ``Sourced`` config records.

        Approved values become ``status="verified"`` (a section is required);
        rejected fields are omitted; un-reviewed fields stay ``unverified``.
        """
        by_name = {f.name: f for f in self.fields}
        decided = {d.field_name: d for d in decisions}
        out: dict[str, Sourced] = {}
        for name, f in by_name.items():
            decision = decided.get(name)
            if decision is None:
                out[name] = Sourced(
                    value=_plain(f.value),
                    source=f.document_id,
                    section=f.section,
                    status="unverified",
                    note=f"{f.method} extraction; not reviewed",
                )
                continue
            if decision.decision == "reject":
                continue
            value = decision.corrected_value if decision.decision == "correct" else f.value
            section = decision.section or f.section
            out[name] = Sourced(
                value=_plain(value),
                source=f.document_id,
                section=section,
                status="verified" if section else "unverified",
                note=(
                    f"reviewed by {decision.reviewer}: {decision.decision}. {decision.comment}"
                ).strip(),
            )
        return out


def _plain(value: Any) -> Any:
    if isinstance(value, tuple):
        return list(value)
    return value


__all__ = ["ExtractionPipeline", "ReviewDecision", "extract_capital_structure"]
