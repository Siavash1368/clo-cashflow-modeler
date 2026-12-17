"""Document extraction: normalisation, parsing, regex, AI interface and review gate.

Uses a short SYNTHETIC HTML fixture written for these tests (not copied from a
filing). A test against the real indenture runs only when it has been
downloaded locally (data/raw is git-ignored).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from clo_modeler.exceptions import DataExtractionError
from clo_modeler.extraction import (
    AIExtractor,
    ExtractionPipeline,
    HTMLDocumentParser,
    OfflineRegexProvider,
    RegexExtractor,
    ReviewDecision,
)
from clo_modeler.extraction.normalize import (
    parse_date,
    parse_money,
    parse_month_year,
    parse_percent,
    parse_spread_bps,
)

pytestmark = pytest.mark.infrastructure

FIXTURE = """<html><body>
<p>ARTICLE I</p><p>Section 1.1</p><p>Definitions</p>
<p>&#8220;Closing Date&#8221;: March 3, 2025.</p>
<p>&#8220;Non-Call Period&#8221;: The period from the Closing Date to but excluding March 3, 2027.</p>
<p>&#8220;Required Overcollateralization Ratio&#8221;: (a) For the Class A Notes, 130.0%; and
(b) for the Class B Notes, 115.5%.</p>
<p>&#8220;Target Initial Par Amount&#8221;: U.S.$400,000,000.</p>
<p>Section 2.3</p><p>Authorized Amount</p>
<table><tr><td>Designation</td><td>Class A Notes</td><td>Class B Notes</td><td>Subordinated Notes</td></tr>
<tr><td>Initial Principal Amount (U.S.$)</td><td>$300,000,000</td><td>$50,000,000</td><td>$60,000,000</td></tr>
<tr><td>Interest Rate</td><td>Benchmark + 1.25%</td><td>Benchmark + 2.10%</td><td>N/A</td></tr>
<tr><td>Interest Deferrable</td><td>No</td><td>Yes</td><td>N/A</td></tr></table>
<p>Section 11.1</p><p>Disbursements</p><p>(a) Interest Proceeds shall be applied...</p>
</body></html>"""


def test_normalisers() -> None:
    assert parse_money("U.S.$304,500,000") == 304_500_000
    assert parse_money("$1.5 million") == 1_500_000
    assert parse_percent("137.1%") == pytest.approx(1.371)
    assert parse_spread_bps("Benchmark + 1.48%") == pytest.approx(148)
    assert parse_date("February 24, 2025") == date(2025, 2, 24)
    assert parse_month_year("April 2029") == (2029, 4)
    with pytest.raises(DataExtractionError):
        parse_percent("n/a")


def test_parser_sections_and_tables() -> None:
    parser = HTMLDocumentParser.from_html(FIXTURE, "FIX-1")
    sections = parser.extract_sections()
    assert {"Section 1.1", "Section 2.3", "Section 11.1"} <= set(sections)
    table = parser.find_table("Initial Principal Amount")
    assert table is not None and table.iloc[1, 1] == "$300,000,000"
    assert '"Closing Date"' in parser.flat_text()  # curly quotes normalised


def test_regex_extractor_on_fixture() -> None:
    parser = HTMLDocumentParser.from_html(FIXTURE, "FIX-1")
    fields = {f.name: f for f in RegexExtractor().extract(parser.flat_text(), "FIX-1")}
    assert fields["closing_date"].value == date(2025, 3, 3)
    assert fields["non_call_period_end"].value == date(2027, 3, 3)
    assert fields["required_oc_ratios"].value == {"A": 1.30, "B": 1.155}
    assert fields["target_initial_par"].value == 400_000_000
    assert fields["stated_maturity_month"].value is None  # not in fixture -> reported, not invented
    assert all(f.verification_status == "unverified" for f in fields.values())
    terms = RegexExtractor.extract_defined_terms(parser.flat_text())
    assert terms["Target Initial Par Amount"].startswith("U.S.$400,000,000")


def test_ai_extractor_offline_and_grounding() -> None:
    parser = HTMLDocumentParser.from_html(FIXTURE, "FIX-1")
    with pytest.raises(DataExtractionError):
        AIExtractor().extract("x", ["closing_date"], "FIX-1")
    out = AIExtractor(OfflineRegexProvider()).extract(parser.flat_text(), ["closing_date"], "FIX-1")
    assert out[0].method == "ai" and out[0].value == "2025-03-03"
    assert out[0].confidence == 0.6 and "quote found" in out[0].note

    class Hallucinating:
        name = "fake"

        def complete(self, prompt: str) -> str:
            return '{"closing_date": {"value": "2031-01-01", "quote": "Closing on Jan 1, 2031"}}'

    bad = AIExtractor(Hallucinating()).extract(parser.flat_text(), ["closing_date"], "FIX-1")
    assert bad[0].confidence == 0.2 and "NOT found" in bad[0].note
    assert bad[0].verification_status == "unverified"


def test_pipeline_review_gate() -> None:
    parser = HTMLDocumentParser.from_html(FIXTURE, "FIX-1")
    pipe = ExtractionPipeline(parser)
    pipe.run()
    names = {f.name for f in pipe.fields}
    assert {
        "tranche.A.original_balance",
        "tranche.B.spread_bps",
        "tranche.B.is_deferrable",
    } <= names
    decisions = [
        ReviewDecision("closing_date", "approve", "analyst", section="Section 1.1 'Closing Date'"),
        ReviewDecision("target_initial_par", "reject", "analyst"),
    ]
    records = pipe.apply_reviews(decisions)
    assert records["closing_date"].status == "verified"
    assert "target_initial_par" not in records
    assert records["non_call_period_end"].status == "unverified"


def test_real_indenture_extraction_matches_config(repo_root: Path, deal_config_path: Path) -> None:
    doc = repo_root / "data/raw/indentures/SRC-001_mfic-ex4_1.htm"
    if not doc.is_file():
        pytest.skip("SRC-001 not downloaded (run scripts/fetch_sec_documents.py --download)")
    from clo_modeler.data.config import load_deal_config

    pipe = ExtractionPipeline(HTMLDocumentParser(doc, "SRC-001"))
    pipe.run()
    comparison = pipe.compare_with_config(load_deal_config(deal_config_path))
    assert (comparison["status"] == "MISMATCH").sum() == 0
    assert (comparison["status"] == "match").sum() >= 30
    ambiguous = set(comparison.loc[comparison["status"] == "ambiguous", "field"])
    assert ambiguous == {"senior_management_fee_rate"}  # 0.00% vs 0.10% after manager change
