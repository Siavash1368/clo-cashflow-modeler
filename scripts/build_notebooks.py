"""Build (and optionally execute) the six analytical notebooks B01-B06.

The notebooks are generated from this script so their content stays in version
control as reviewable Python, uses only the implemented package (no duplicated
financial logic) and can be re-executed deterministically.

Usage (from the repository root)::

    python scripts/build_notebooks.py            # write + execute all notebooks
    python scripts/build_notebooks.py --no-exec  # write only
"""

from __future__ import annotations

import argparse
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parents[1]
NB_DIR = ROOT / "notebooks"

SETUP = """# Setup: locate the repository root so relative paths work from any working directory.
from pathlib import Path
import warnings
warnings.filterwarnings("ignore")
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").is_file())
import pandas as pd
pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 30)
pd.set_option("display.float_format", lambda v: f"{v:,.4f}")
from IPython.display import Image, display
print("repository root found:", ROOT.name)"""

PROVENANCE = (
    "> **Data provenance.** Contractual terms of MFIC Bethesda CLO 2 are **verified** against the "
    "executed indenture (SRC-001) with section references. The collateral portfolio is "
    "**SYNTHETIC** (the actual loan-level holdings and trustee reports are not public). "
    "Scenario inputs are **analytical assumptions**, not forecasts or rating-agency stresses."
)


def md(text: str) -> object:
    return new_markdown_cell(text.strip())


def code(text: str) -> object:
    return new_code_cell(text.strip())


# --------------------------------------------------------------------- B01
def b01() -> list[object]:
    return [
        md(
            """
# B01 — Indenture Reverse Engineering: MFIC Bethesda CLO 2 LLC

**Purpose.** Turn the executed indenture into a structured, source-referenced deal model:
identity, capital structure, payment schedule, coverage tests, fees, collateral definitions
and the three Priorities of Payments — and record what is *not* modeled.

"""
            + PROVENANCE
        ),
        code(SETUP),
        md("""
## 1. Source documents

The primary source is the Indenture dated as of February 24, 2025 between MFIC Bethesda CLO 2 LLC
(Issuer) and Deutsche Bank National Trust Company (Trustee), filed as exhibit 4.1 to the sponsor's
10-Q (EDGAR accession 0000950170-25-069131). Retrieval dates and SHA-256 hashes are in
`docs/SOURCE_REGISTER.md`; downloaded files are git-ignored (`data/raw/`).
"""),
        code("""
from clo_modeler.data.config import load_deal_config
from clo_modeler.core import DealTerms

config = load_deal_config(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml")
terms = DealTerms.from_config(config)
raw = ROOT / "data/raw/indentures/SRC-001_mfic-ex4_1.htm"
print("model type:", config.model_type, "| version:", config.version)
print("local copy of SRC-001 present:", raw.is_file())
print("populated values by verification status:", config.status_counts())
print("TBD contractual fields:", config.tbd_fields())
"""),
        md("""
## 2. Transaction identity and key dates

`DealTerms` is immutable; every populated field carries a `SourceReference`.
The Payment Date schedule follows §1.1 "Payment Date": the 23rd of January, April, July and
October, commencing July 2025, rolled to the next Business Day (weekend-only calendar, A-011).
"""),
        code("""
rows = []
for field in ["issuer_name", "closing_date", "first_payment_date", "payment_frequency_months",
              "determination_offset_business_days", "effective_date", "reinvestment_period_end",
              "non_call_period_end", "stated_maturity"]:
    ref = terms.sources.get(field)
    rows.append({"term": field, "value": getattr(terms, field),
                 "section": ref.section if ref else None, "status": ref.status.value if ref else None})
pd.DataFrame(rows)
"""),
        code("""
schedule = terms.payment_dates()
pd.DataFrame({"payment_date": schedule[:6] + schedule[-2:],
              "determination_date": [terms.determination_date(d) for d in schedule[:6] + schedule[-2:]]})
"""),
        md("""
## 3. Capital structure (Indenture §2.3)

Total authorised amount U.S.$529,600,000. Classes C and D are *Secured Deferrable*: unpaid
interest is deferred and capitalised while a Priority Class is outstanding (§2.7(a)).
Interest accrues on Actual/360 (§2.7(g)) at the Benchmark (3M Term SOFR, floored at zero) plus
the class spread.
"""),
        code("""
cap = pd.DataFrame([{
    "class": t.tranche_id, "original_balance": t.original_balance, "spread_bps": t.spread_bps,
    "deferrable": t.is_deferrable, "subordinated": t.is_subordinated, "day_count": t.day_count,
    "share_of_capital": t.original_balance / sum(x.original_balance for x in terms.tranches),
    "source": t.sources["original_balance"].section} for t in terms.tranches])
cap
"""),
        code("""
from clo_modeler.validation import ContractualValidator
checks = ContractualValidator().check_capital_structure(terms, authorised_amount=529_600_000)
pd.DataFrame([c.as_dict() for c in checks])[["name", "passed", "detail"]]
"""),
        md("""
## 4. Coverage tests

* **Overcollateralization Ratio** = Adjusted Collateral Principal Amount / Aggregate Outstanding
  Amount of the class and each Priority Class (incl. Deferred Interest on C and D).
* **Interest Coverage Ratio** = (A − B) / C — Collateral Interest Amount less amounts under interest
  clauses (A) and (B), over interest due on the class and senior classes; applicable from the
  Determination Date before the second Payment Date.
* Event of Default par test (§5.1(g)): (Collateral Principal Amount + Market Value of Defaulted
  Obligations) / Class A-1 must be at least 102.5%.
"""),
        code("""
pd.DataFrame([{"test": t.name, "classes": "+".join(t.classes), "threshold": t.threshold,
               "first_test_period": t.first_test_period, "section": t.source_section}
              for t in (*terms.oc_tests, *terms.ic_tests)])
"""),
        md("""
## 5. Fees and collateral definitions

The Collateral Management Fee is **0.00% per annum while MFIC is the Collateral Manager**
(0.10% if replaced) — the sponsor-affiliated manager earns no fee. There is no subordinated or
incentive fee clause in §11.1. The Administrative Expense Cap is 0.020% p.a. of the Fee Basis
Amount (ACT/360) plus U.S.$200,000 p.a. (30/360).
"""),
        code("""
fees = pd.DataFrame([{"term": k, "value": getattr(terms.fees, k), "section": v.section}
                     for k, v in terms.fees.sources.items()])
coll = pd.DataFrame([{"term": k, "value": getattr(terms.collateral_terms, k), "section": v.section}
                     for k, v in terms.collateral_terms.sources.items()])
display(fees); display(coll)
"""),
        md("""
## 6. Priority of Payments as data

Each clause of §11.1(a)(i) (interest), (ii) (principal) and (iii) (enforcement) is a
`PaymentRule` record: clause label, category, payee, gating condition and section. The engine
interprets the records; no clause sequence is hard-coded in Python.
"""),
        code("""
def rules_frame(rules):
    return pd.DataFrame([{"clause": r.step_id, "category": r.category.value, "payee": r.payee,
                          "condition": r.condition, "description": r.description} for r in rules])
rules_frame(terms.interest_rules)
"""),
        code("rules_frame(terms.principal_rules)"),
        code("""
print("Note Payment Sequence (§1.1):", " -> ".join(f"{a}:{t}" for a, t in terms.note_payment_sequence))
rules_frame(terms.enforcement_rules).head(8)
"""),
        md("""
## 7. Unresolved provisions

Provisions that exist in the documents but are not modeled are recorded explicitly with the
treatment applied — the transaction-specific model never silently substitutes an assumption.
"""),
        code("""
pd.DataFrame([{"provision": p.provision, "section": p.section, "treatment": p.treatment}
              for p in terms.unresolved_provisions])
"""),
        md("""
## 8. Configuration generation and executability

`DealTerms.execution_issues()` lists anything that would prevent a transaction-specific run
(missing terms, clauses without verified sections, blocking provisions).
"""),
        code(
            'print("execution issues:", terms.execution_issues() or "none — terms are executable")'
        ),
    ]


# --------------------------------------------------------------------- B02
def b02() -> list[object]:
    return [
        md("""
# B02 — Document Extraction

**Purpose.** Demonstrate a reproducible pipeline that turns an SEC filing into structured,
source-referenced candidate terms, normalises them, compares them with the deal configuration
and gates every value behind human review. AI extraction is optional and provider-independent.
"""),
        code(SETUP),
        md("""
## 1. Loading the filing

SEC retrieval uses `scripts/fetch_sec_documents.py` (declared User-Agent from `.env`, rate
limited, fixed URL list). If the filing has not been downloaded, this notebook falls back to the
committed extraction output in `data/reference/` so it still runs offline.
"""),
        code("""
from clo_modeler.extraction import HTMLDocumentParser, ExtractionPipeline, RegexExtractor
raw = ROOT / "data/raw/indentures/SRC-001_mfic-ex4_1.htm"
HAVE_DOC = raw.is_file()
if HAVE_DOC:
    parser = HTMLDocumentParser(raw, "SRC-001")
    text = parser.extract_text()
    print(f"characters: {len(text):,}  sha256: {parser.sha256[:16]}...")
else:
    print("SRC-001 not downloaded; using data/reference/mfic_extracted_fields.csv")
"""),
        md("## 2. HTML parsing: sections and tables"),
        code("""
if HAVE_DOC:
    sections = parser.extract_sections()
    print(len(sections), "operative section headings, e.g.", list(sections)[:6])
    print(sections["Section 11.1"][:400], "...")
"""),
        code("""
if HAVE_DOC:
    display(parser.find_table("Initial Principal Amount", "Interest Rate"))
"""),
        md("""
## 3. Regular-expression extraction

`RegexExtractor` first splits Article I into defined terms (`"Term": definition`), then applies
definition-scoped patterns with typed parsers (dates, money, percentages, month-year). Ambiguous
results are flagged instead of guessed — e.g. the Collateral Management Fee definition contains
both 0.00% (while MFIC manages) and 0.10% (after replacement).
"""),
        code("""
from clo_modeler.extraction.normalize import parse_money, parse_percent, parse_spread_bps, parse_date
print(parse_money("U.S.$304,500,000"), parse_percent("137.1%"), parse_spread_bps("Benchmark + 1.48%"),
      parse_date("February 24, 2025"))
if HAVE_DOC:
    terms = RegexExtractor.extract_defined_terms(parser.flat_text())
    print(len(terms), "defined terms;", '"Non-Call Period":', terms["Non-Call Period"][:90])
"""),
        code("""
from clo_modeler.data.config import load_deal_config
config = load_deal_config(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml")
if HAVE_DOC:
    pipeline = ExtractionPipeline(parser)
    fields = pipeline.run()
    extracted = pipeline.to_frame()
    pipeline.export(ROOT / "data/reference", "mfic_extracted_fields")
else:
    extracted = pd.read_csv(ROOT / "data/reference/mfic_extracted_fields.csv")
extracted[["name", "value", "section", "method", "confidence", "verification_status", "note"]]
"""),
        md("""
## 4. Validation against the configuration

Every extracted value is compared with the verified configuration. `MISMATCH` would stop the
workflow; `ambiguous` requires a reviewer decision.
"""),
        code("""
if HAVE_DOC:
    comparison = pipeline.compare_with_config(config)
    display(comparison[["field", "extracted", "configured", "status", "method"]])
    print(comparison["status"].value_counts().to_dict())
"""),
        md("""
## 5. Optional AI-assisted extraction

`AIExtractor` accepts any object with `complete(prompt) -> str`. No credentials are needed to
run this notebook: `OfflineRegexProvider` is a deterministic stand-in that answers the same JSON
contract. Every AI value is grounded (its quoted evidence must occur in the document) and stays
`unverified`.
"""),
        code("""
from clo_modeler.extraction import AIExtractor, OfflineRegexProvider
if HAVE_DOC:
    ai = AIExtractor(OfflineRegexProvider(), max_chars=2_000_000)
    ai_fields = ai.extract(parser.flat_text(), ["closing_date", "target_initial_par", "ccc_excess_threshold"], "SRC-001")
    display(pd.DataFrame([f.as_dict() for f in ai_fields])[["name", "value", "method", "confidence", "verification_status", "note"]])
"""),
        md("""
## 6. Human review gate

Only an explicit reviewer decision with a section reference produces a `verified` record.
"""),
        code("""
from clo_modeler.extraction import ReviewDecision
if HAVE_DOC:
    records = pipeline.apply_reviews([
        ReviewDecision("closing_date", "approve", "analyst", section="§1.1 'Closing Date'"),
        ReviewDecision("senior_management_fee_rate", "correct", "analyst", corrected_value=0.0,
                       section="§1.1 'Collateral Management Fee' (i)", comment="MFIC is manager"),
    ])
    display(pd.DataFrame([{"field": k, "value": v.value, "status": v.status, "note": v.note}
                          for k, v in list(records.items())[:6]] +
                         [{"field": "senior_management_fee_rate", **{k: getattr(records["senior_management_fee_rate"], k) for k in ("value", "status", "note")}}]))
"""),
        md("""
## 7. Structured outputs and data dictionary

Outputs are written as CSV and Parquet (`data/reference/mfic_extracted_fields.*`). Column
definitions are in `docs/DATA_DICTIONARY.md`.
"""),
        code(
            'print(sorted(p.name for p in (ROOT / "data/reference").glob("mfic_extracted_fields.*")))'
        ),
    ]


# --------------------------------------------------------------------- B03
def b03() -> list[object]:
    return [
        md(
            """
# B03 — Collateral and Compliance

**Purpose.** Load the (synthetic) collateral tape, compute loan-level cash flows by hand and with
the package, project defaults/recoveries, aggregate to the pool and evaluate the MFIC
Concentration Limitations and portfolio metrics.

"""
            + PROVENANCE
        ),
        code(SETUP),
        code("""
from datetime import date
from clo_modeler.core import VerificationStatus
from clo_modeler.data import CollateralDataLoader
loader = CollateralDataLoader(ROOT / "data/synthetic/mfic_synthetic_portfolio.csv", VerificationStatus.SYNTHETIC)
tape = loader.read()
print("data-quality issues:", loader.validate(tape))
pool = loader.to_pool(tape)
print(f"{len(pool)} synthetic loans, par {pool.calculate_par_balance():,.0f}")
tape.head()
"""),
        md("""
## 1. One loan by hand

Floating coupon = max(SOFR, floor) + spread. Interest = par × coupon × days/360.
"""),
        code("""
loan = next(iter(pool))
start, end, sofr = date(2025, 2, 24), date(2025, 7, 9), 0.0375
coupon = max(sofr, loan.terms.reference_rate_floor or 0) + loan.terms.spread_bps / 1e4
by_hand = loan.state.current_par * coupon * (end - start).days / 360
print(f"{loan.loan_id}: par {loan.state.current_par:,.0f}, coupon {coupon:.4%}")
print(f"by hand {by_hand:,.2f} | package {loan.accrue_interest(start, end, sofr):,.2f}")
"""),
        md("""
## 2. Defaults, recoveries and prepayments

Annual rates convert to period probabilities with p = 1 − (1 − annual)^t (t = days/365).
Event order within a period: default → recovery → interest → scheduled principal → prepayment,
so no dollar is both defaulted and prepaid.
"""),
        code("""
from clo_modeler.core import ScenarioAssumptions
sc = ScenarioAssumptions("illustration", cpr=0.15, cdr=0.03, recovery_rate=0.6, recovery_lag_months=6,
                         reference_rate_curve=(0.0375,))
rows = []
demo = pool.copy()
d0 = date(2025, 2, 24)
from clo_modeler.core.conventions import add_months
for k in range(1, 9):
    d1 = add_months(d0, 3)
    flows = demo.aggregate_cashflows(d0, d1, sc, k)
    rows.append({"period": k, "start": d0, **flows}); d0 = d1
proj = pd.DataFrame(rows)
proj[["period", "beginning_par", "default", "recovery", "realized_loss", "interest", "scheduled_principal", "prepayment", "ending_par"]]
"""),
        code("""
check = proj["beginning_par"] - proj["default"] - proj["scheduled_principal"] - proj["prepayment"] - proj["ending_par"]
print("par roll-forward max abs difference:", float(check.abs().max()))
"""),
        md("""
## 3. Portfolio metrics

WAS, WAL and WARR are par-weighted over performing loans. WARF uses an **illustrative** idealized
rating-factor scale and the diversity figure is an **illustrative** effective number of obligors
(1/HHI) — not the Fitch/S&P methodologies referenced by the indenture.
"""),
        code("""
from clo_modeler.compliance import PortfolioMetrics
m = PortfolioMetrics(pool)
pd.Series(m.summary(date(2025, 2, 24))).to_frame("value")
"""),
        code("""
dist = pd.DataFrame({"rating share": pd.Series(m.rating_distribution())})
ind = pd.DataFrame({"industry share": pd.Series(m.industry_distribution())}).head(8)
display(dist); display(ind)
"""),
        md("""
## 4. Concentration Limitations (Indenture §1.1) and the WAL test

Measured against the Collateral Principal Amount. Each outcome has observed value, threshold,
pass/fail, margin and the clause citation.
"""),
        code("""
from clo_modeler.core import DealTerms
from clo_modeler.data.config import load_deal_config
from clo_modeler.compliance import ConcentrationTests, CollateralQualityTests
terms = DealTerms.from_config(load_deal_config(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml"))
conc = ConcentrationTests(terms.concentration_limits, source="Indenture §1.1 'Concentration Limitations'")
out = pd.DataFrame([c.as_dict() for c in conc.evaluate(pool)])
out[["name", "value", "threshold", "passed", "margin"]]
"""),
        code("""
wal_limit = terms.wal_test_limit(date(2025, 2, 24))
q = CollateralQualityTests().evaluate(m, date(2025, 2, 24), wal_limit=wal_limit)
pd.DataFrame([c.as_dict() for c in q])[["name", "value", "threshold", "passed", "margin"]]
"""),
        md("""
## 5. Eligibility of a reinvestment candidate (maintain-or-improve)
"""),
        code("""
from clo_modeler.lifecycle import ReinvestmentManager
from clo_modeler.compliance import EligibilityTests
from clo_modeler.compliance.eligibility import EligibilityCriteria
mgr = ReinvestmentManager(terms, EligibilityTests(EligibilityCriteria(max_maturity=terms.stated_maturity)), conc)
from clo_modeler.engine import build_initial_state
state = build_initial_state(terms, pool.copy())
scenario = ScenarioAssumptions("r", reinvestment_price=0.99, reinvestment_spread_bps=450, reinvestment_term_years=5,
                               reference_rate_curve=(0.0375,))
cand = mgr.build_candidate(5_000_000, scenario, date(2025, 7, 23), 1, 1)
checks = mgr.purchase_checks(cand, state, date(2025, 7, 23), 5_000_000)
print("eligible:", mgr.evaluate_purchase(cand, state, date(2025, 7, 23), 5_000_000))
pd.DataFrame([c.as_dict() for c in checks])[["name", "category", "value", "threshold", "passed"]].head(10)
"""),
    ]


# --------------------------------------------------------------------- B04
def b04() -> list[object]:
    return [
        md(
            """
# B04 — CLO Cash Flow Engine

**Purpose.** Run the integrated engine `(S_{t+1}, CF_t) = F(S_t, Θ, X_t)` for MFIC Bethesda CLO 2:
period sequence, coverage tests, interest and principal waterfalls with audit traces,
reinvestment, and tranche-level cash flows.

"""
            + PROVENANCE
        ),
        code(SETUP),
        code("""
from clo_modeler.engine import SimulationRunner
runner = SimulationRunner(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml", ROOT / "configs/scenarios/base.yaml")
runner.build()
terms, state0, scenario, engine = runner.terms, runner.initial_state, runner.scenario, runner.engine
print(state0.capital_structure, state0.pool)
print("scenario:", scenario.name, "| CPR", scenario.cpr, "| CDR", scenario.cdr, "| SOFR", scenario.reference_rate(1))
"""),
        md("""
## 1. One step: `engine.step(state, terms, scenario)`

The input state is never mutated; the step returns a new state and the period's cash flows.
"""),
        code("""
state1, p1 = engine.step(state0, terms, scenario)
print("payment date", p1.payment_date, "| accrual", p1.accrual_start, "->", p1.accrual_end,
      "| collection", p1.collection_start, "->", p1.collection_end)
print("input state untouched:", state0.period == 0)
pd.Series({"interest proceeds": sum(p1.interest_proceeds.values()), "principal proceeds": sum(p1.principal_proceeds.values()),
           "note interest": sum(p1.tranche_interest_paid.values()), "collateral purchases": p1.collateral_purchases,
           "subordinated distributions": p1.subordinated_distributions, "closing cash": p1.closing_cash}).to_frame("USD")
"""),
        md("""
### Note interest check

I = B × (SOFR + spread) × days/360 with 149 days from 2025-02-24 to 2025-07-23.
"""),
        code("""
dcf = (p1.accrual_end - p1.accrual_start).days / 360
pd.DataFrame([{"class": t.tranche_id, "by hand": t.original_balance * (0.0375 + t.spread_bps / 1e4) * dcf,
               "engine": p1.tranche_interest_paid[t.tranche_id]} for t in terms.secured_tranches])
"""),
        md("""
## 2. Coverage tests on the Determination Date

Adjusted Collateral Principal Amount includes the period's principal cash (Principal Proceeds
on deposit). Results carry the threshold, cushion and the pro-forma cure amount.
"""),
        code(
            'pd.DataFrame([c.as_dict() for c in p1.coverage_tests])[["name", "value", "threshold", "passed", "margin", "source"]]'
        ),
        md("## 3. Waterfall audit trace (interest and principal, period 1)"),
        code("""
trace = pd.DataFrame(p1.waterfall_trace)
trace[["waterfall", "step_id", "description", "condition_met", "cash_before", "amount_due", "paid", "unpaid", "cash_after", "explanation"]]
"""),
        md("## 4. Full projection"),
        code("""
result = runner.run()
frame = result.to_frame()
frame[["period", "payment_date", "lifecycle", "interest_proceeds", "principal_proceeds", "collateral_purchases",
       "note_interest_paid", "note_principal_paid", "subordinated_distributions", "collateral.ending_par"]].iloc[[0, 4, 8, 15, 16, 17, 20, 24, -1]]
"""),
        code("""
tcf = result.tranche_cashflows()
pivot = tcf.pivot_table(index="payment_date", columns="tranche_id", values="ending_balance")
pivot.iloc[[0, 15, 16, 18, 20, 22, 24]]
"""),
        code("""
from clo_modeler.analytics import ReportGenerator
rg = ReportGenerator(ROOT / "reports")
fig_dir = ROOT / "reports/figures/notebooks"; fig_dir.mkdir(parents=True, exist_ok=True)
display(Image(str(rg.chart_tranche_balances(result, fig_dir / "b04_tranche_balances.png"))))
display(Image(str(rg.chart_cash_distributions(result, fig_dir / "b04_cash.png"))))
"""),
        md("""
## 5. Reinvestment and the end of the Reinvestment Period

Through the April 2029 Payment Date principal is reinvested (clause (L)); afterwards it pays the
notes in the Note Payment Sequence (clause (M)).
"""),
        code("""
lifecycle = frame[["payment_date", "lifecycle", "collateral_purchases", "note_principal_paid"]]
lifecycle[(lifecycle.payment_date >= pd.Timestamp("2028-10-01").date()) & (lifecycle.payment_date <= pd.Timestamp("2030-01-31").date())]
"""),
        md("""
## 6. A stressed period: cash diversion and deferral

Under `severe_combined`, the Class C/D coverage tests fail and Interest Proceeds are diverted to
senior principal (clauses (F)/(H)/(K)); Class D interest is deferred.
"""),
        code("""
severe = SimulationRunner(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml", ROOT / "configs/scenarios/severe_combined.yaml").run()
p = next(p for p in severe.periods if p.diverted_interest() > 0)
print(p.payment_date, p.events)
pd.DataFrame(p.waterfall_trace).query("waterfall == 'interest' and paid > 0")[["step_id", "description", "amount_due", "paid", "explanation"]]
"""),
        code(
            'print("validation passed in every period (base, severe):", result.validation_passed(), severe.validation_passed())'
        ),
    ]


# --------------------------------------------------------------------- B05
def b05() -> list[object]:
    return [
        md("""
# B05 — Validation and Reconciliation

**Purpose.** Show — with independent hand calculations — that the engine's components and the
integrated runs are financially consistent, and state clearly what could *not* be reconciled.

Validation layers: (1) independent numerical benchmarks; (2) model-internal accounting
invariants every period; (3) contractual-behaviour checks; (4) external reconciliation where
public data exists.
"""),
        code(SETUP),
        code("""
from datetime import date
from clo_modeler.collateral import CollateralPool, Loan, LoanState, LoanTerms
from clo_modeler.core import DayCountConvention, ScenarioAssumptions
loan = Loan(LoanTerms("L1", "Synthetic", 1_000_000, date(2030, 1, 1), spread_bps=350, reference_rate_floor=0.01,
                      day_count=DayCountConvention.ACT_360), LoanState(1_000_000))
print("1. one loan, 90 days:  expected 1,000,000 x 6.50% x 90/360 = 16,250.00 ->",
      f"{loan.accrue_interest(date(2025,1,1), date(2025,4,1), 0.03):,.2f}")
print("   floor binds:         expected 1,000,000 x 4.50% x 0.25 = 11,250.00 ->",
      f"{loan.accrue_interest(date(2025,1,1), date(2025,4,1), 0.005):,.2f}")
"""),
        md("""
## 1. Independent benchmarks

The full set (13 cases incl. passing/failing OC, cure amounts, interest diversion, principal
waterfall, reinvestment, enforcement and a full life to Stated Maturity) lives in
`tests/benchmarks/test_independent_benchmarks.py`; each docstring states the hand calculation.
Here the suite is executed and summarised.
"""),
        code("""
import subprocess, sys
r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(ROOT / "tests/benchmarks")],
                   capture_output=True, text=True, cwd=ROOT)
print(r.stdout[-600:])
"""),
        md("""
### Failing OC test and cure amounts (worked)

Adjusted par 92m, Class A 80m, required 120%: ratio 115% fails.
Cure paid from Interest Proceeds (numerator fixed): P = 80 − 92/1.2 = 3.333m.
Cure paid from principal cash that sits in the numerator: P = (1.2·80 − 92)/(1.2 − 1) = 20m.
"""),
        code("""
from clo_modeler.coverage import OCTest
oc = OCTest("Class A OC", "A", 1.20)
print(oc.evaluate(92e6, 80e6).detail)
print(f"interest-funded cure {oc.cure_amount(92e6, 80e6):,.2f} | principal-funded cure {oc.cure_amount(92e6, 80e6, numerator_reduces=True):,.2f}")
"""),
        md("""
## 2. Accounting invariants on every period of every scenario

Cash conservation, collateral and defaulted-par roll-forwards, note roll-forwards, non-negative
balances and no overpayment. Passing these shows internal consistency only.
"""),
        code("""
from clo_modeler.analytics import ScenarioRunner
names = ["base", "high_default", "low_recovery", "delayed_recovery", "high_prepay", "rates_up", "rates_down",
         "severe_combined", "early_rp_end", "optional_call"]
results = ScenarioRunner(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml",
                         [ROOT / f"configs/scenarios/{n}.yaml" for n in names]).run_all()
val = pd.concat([r.validation_frame().assign(scenario=n) for n, r in results.items()])
summary = val.groupby("scenario").agg(checks=("passed", "size"), failed=("passed", lambda s: int((s == False).sum())),
                                      worst_abs_difference=("value", lambda s: float(s.abs().max())))
summary
"""),
        md("## 3. Contractual-behaviour checks"),
        code("""
from clo_modeler.core import DealTerms
from clo_modeler.data.config import load_deal_config
from clo_modeler.validation import ContractualValidator
config = load_deal_config(ROOT / "configs/deals/mfic_bethesda_clo_2.yaml")
terms = DealTerms.from_config(config)
v = ContractualValidator()
checks = v.check_source_coverage(config) + v.check_capital_structure(terms, 529_600_000)
for n, r in results.items():
    checks += [c for c in v.check_simulation_behaviour(r, terms)]
cdf = pd.DataFrame([c.as_dict() for c in checks])
print(f"{int(cdf.passed.sum())}/{len(cdf)} contractual checks passed")
cdf.drop_duplicates("name")[["name", "passed", "detail", "source"]]
"""),
        md("""
## 4. Boundary conditions and sensitivities

* Zero defaults/prepayments: no realized losses, no diversion.
* 100% CDR in one period: all par defaults, recoveries arrive after the lag.
* Monotonicity: higher CDR → lower subordinated distributions; higher SOFR → higher note coupons.
"""),
        code("""
deal = ScenarioRunner.deal_table(results).set_index("scenario")
print("subordinated distributions decrease with credit stress:",
      deal.loc["base", "subordinated_distributions"] > deal.loc["high_default", "subordinated_distributions"] > deal.loc["severe_combined", "subordinated_distributions"])
print("higher SOFR -> more note interest:",
      results["rates_up"].to_frame().note_interest_paid.sum() > results["base"].to_frame().note_interest_paid.sum() > results["rates_down"].to_frame().note_interest_paid.sum())
deal[["cumulative_default_pct", "cumulative_realized_loss", "cumulative_diverted_interest", "subordinated_distributions"]]
"""),
        md("""
## 5. External reconciliation

No authentic trustee report for MFIC Bethesda CLO 2 is public, so **period-level cash-flow
reconciliation could not be performed**. The only external transaction-level data points are the
sponsor's reported Class A-1/A-2/B/C balances ($399.0m at 2025-12-31 and 2026-09-30). The model's
balances agree — a weak test, because no principal is due while the Reinvestment Period runs and
coverage tests pass.
"""),
        code("""
from clo_modeler.validation.reconciliation import PUBLIC_BALANCE_REFERENCES, ReconciliationEngine
base = results["base"]
rows = []
for ref in PUBLIC_BALANCE_REFERENCES:
    last = [p for p in base.periods if p.payment_date <= ref["as_of"]][-1]
    rows.append({"period": str(ref["as_of"]), "item": "A-1+A-2+B+C", "value": sum(last.tranche_balances[c] for c in ref["classes"])})
model = pd.DataFrame(rows)
reference = pd.DataFrame([{"period": str(r["as_of"]), "item": "A-1+A-2+B+C", "value": r["principal_outstanding"]} for r in PUBLIC_BALANCE_REFERENCES])
ReconciliationEngine().compare(model, reference)
"""),
        md("""
## Conclusions

* Implemented and independently benchmarked: loan accrual, default/recovery timing, metrics,
  tranche interest/deferral, OC/IC ratios and cures, all three waterfalls, reinvestment,
  enforcement, full-life termination.
* Every period of every scenario passes the accounting invariants.
* Not validated: agreement with trustee cash flows (unavailable), agency methodologies (not
  reproduced), and the actual MFIC collateral (synthetic portfolio used).
"""),
    ]


# --------------------------------------------------------------------- B06
def b06() -> list[object]:
    return [
        md(
            """
# B06 — Projections and Reporting

**Purpose.** Scenario projections for MFIC Bethesda CLO 2 (verified structure, synthetic
collateral): credit and rate sensitivities, coverage-ratio evolution, tranche analytics (WAL,
IRR, discount margin, losses), comparison tables, charts, exports and a small Monte Carlo.

"""
            + PROVENANCE
        ),
        code(SETUP),
        code("""
from clo_modeler.analytics import ScenarioRunner, ReportGenerator, TrancheAnalytics
names = ["base", "high_default", "low_recovery", "delayed_recovery", "high_prepay", "rates_up", "rates_down",
         "severe_combined", "early_rp_end", "optional_call"]
deal_path = ROOT / "configs/deals/mfic_bethesda_clo_2.yaml"
results = ScenarioRunner(deal_path, [ROOT / f"configs/scenarios/{n}.yaml" for n in names]).run_all()
from clo_modeler.data.config import load_scenario_config
pd.DataFrame([{"scenario": n, **{k: getattr(load_scenario_config(ROOT / f"configs/scenarios/{n}.yaml"), k)
              for k in ("cpr", "cdr", "recovery_rate", "recovery_lag_months", "ccc_migration_rate")},
              "description": load_scenario_config(ROOT / f"configs/scenarios/{n}.yaml").description} for n in names])
"""),
        md("## 1. Deal-level comparison"),
        code('ScenarioRunner.deal_table(results).drop(columns=["validation_passed"])'),
        md("## 2. Tranche analytics (price = par)"),
        code("""
summary = ScenarioRunner.summary_table(results)
summary[summary.tranche_id.isin(["A-1", "C", "D", "SUB"])][["scenario", "tranche_id", "wal_years", "irr", "discount_margin",
        "principal_loss", "deferred_interest", "first_shortfall_date", "redemption_date"]]
"""),
        md("""
**Reading the table.** At par with no principal loss the discount margin equals the contractual
spread (148 bp for A-1) — a built-in consistency check. IRRs move with SOFR (floating coupons);
the subordinated notes' IRR absorbs credit stress. WAL is computed on principal actually received.
"""),
        md("## 3. Charts"),
        code("""
rg = ReportGenerator(ROOT / "reports")
report = rg.scenario_report(results, focus_tranches=["A-1", "D"], title="MFIC Bethesda CLO 2 LLC")
figs = ROOT / "reports/figures/mfic_bethesda_clo_2"
for name in ["capital_structure", "collateral_balance", "oc_ratios_base", "ic_ratios_base", "oc_ratios_stress",
             "cash_distributions_stress", "scenario_diversion", "scenario_balance_A-1", "scenario_balance_D"]:
    display(Image(str(figs / f"{name}.png")))
"""),
        md("## 4. Coverage-ratio evolution under stress"),
        code("""
cov = results["severe_combined"].coverage_frame()
cov.pivot_table(index="payment_date", columns="name", values="value").iloc[:20]
"""),
        md("""
## 5. Monte Carlo extension (stochastic whole-loan defaults)

Independent loan defaults with the base-case MDR; path seeds `base_seed + i`. Running mean and
standard error show convergence. Independence understates tail risk (no correlation model).
"""),
        code("""
from clo_modeler.engine import SimulationRunner
from clo_modeler.analytics import MonteCarloRunner
r = SimulationRunner(deal_path, ROOT / "configs/scenarios/high_default.yaml"); r.build()
mc = MonteCarloRunner(r.terms, r.pool, r.scenario).run(n_paths=40, base_seed=1000)
display(mc.summary())
conv = mc.convergence[mc.convergence.statistic == "irr_SUB"]
conv.iloc[[0, 9, 19, 29, -1]]
"""),
        md("## 6. Exports"),
        code("""
print("report:", report.relative_to(ROOT))
print(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "reports/scenarios/mfic_bethesda_clo_2").glob("*")))
"""),
    ]


NOTEBOOKS = {
    "B01_Indenture_Reverse_Engineering": b01,
    "B02_Document_Extraction": b02,
    "B03_Collateral_and_Compliance": b03,
    "B04_CLO_Cashflow_Engine": b04,
    "B05_Validation_and_Reconciliation": b05,
    "B06_Projections_and_Reporting": b06,
}


def main() -> int:
    """Write and (unless ``--no-exec``) execute every notebook in place."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-exec", action="store_true")
    parser.add_argument("--only", nargs="*", default=None)
    args = parser.parse_args()
    for name, builder in NOTEBOOKS.items():
        if args.only and name not in args.only:
            continue
        nb = new_notebook(cells=builder())
        nb.metadata["kernelspec"] = {
            "name": "python3",
            "display_name": "Python 3",
            "language": "python",
        }
        nb.metadata["language_info"] = {"name": "python"}
        path = NB_DIR / f"{name}.ipynb"
        if not args.no_exec:
            from nbclient import NotebookClient

            NotebookClient(
                nb,
                timeout=900,
                kernel_name="python3",
                resources={"metadata": {"path": str(NB_DIR)}},
            ).execute()
        nbformat.write(nb, path)
        print("wrote", path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
