"""Shared pytest fixtures.

``tiny_*`` fixtures build a small, hand-computable SYNTHETIC CLO used by the
independent benchmarks (tests/benchmarks). Its numbers are chosen so expected
results can be derived with pencil and paper; they are not transaction data.

Tiny deal: Class A 80,000,000 (Benchmark + 100 bp, non-deferrable), Class B
10,000,000 (Benchmark + 200 bp, deferrable), Subordinated 15,000,000.
OC tests: A 120%, A/B 110%. Quarterly payments on the 1st, ACT/360, no fees.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from clo_modeler.collateral import CollateralPool, Loan, LoanState, LoanTerms
from clo_modeler.core import DayCountConvention, DealTerms, ScenarioAssumptions, TransactionState
from clo_modeler.core.terms import CollateralTerms, FeeTerms
from clo_modeler.coverage import ICTest, OCTest
from clo_modeler.liabilities import CapitalStructure, Tranche, TrancheTerms, TransactionAccounts
from clo_modeler.waterfall import PaymentCategory, PaymentRule

REPO_ROOT = Path(__file__).resolve().parents[1]
ACT360 = DayCountConvention.ACT_360


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Absolute path of the repository root."""
    return REPO_ROOT


@pytest.fixture(scope="session")
def deal_config_path(repo_root: Path) -> Path:
    """Path of the MFIC Bethesda CLO 2 transaction-specific configuration."""
    return repo_root / "configs" / "deals" / "mfic_bethesda_clo_2.yaml"


@pytest.fixture(scope="session")
def illustrative_config_path(repo_root: Path) -> Path:
    """Path of the illustrative CLO configuration."""
    return repo_root / "configs" / "deals" / "illustrative_bsl_clo.yaml"


def _rule(step: str, cat: PaymentCategory, payee: str | None = None, **kw: object) -> PaymentRule:
    return PaymentRule(step, step, cat, payee=payee, source_section="tiny", **kw)  # type: ignore[arg-type]


def make_tiny_terms(**overrides: object) -> DealTerms:
    """Programmatic tiny deal (see module docstring)."""
    C = PaymentCategory
    nps = (("principal", "A"), ("interest", "B"), ("deferred", "B"), ("principal", "B"))
    interest = (
        _rule("I1", C.TAXES_AND_FEES, "taxes"),
        _rule("I2", C.ADMINISTRATIVE_EXPENSES, "admin_capped"),
        _rule("I3", C.MANAGEMENT_FEE, "senior_management_fee"),
        _rule("I4", C.NOTE_INTEREST, "A"),
        _rule("I5", C.COVERAGE_TEST_CURE, condition="coverage_fail:A", params={"group": "A"}),
        _rule("I6", C.NOTE_INTEREST, "B"),
        _rule("I7", C.COVERAGE_TEST_CURE, condition="coverage_fail:AB", params={"group": "AB"}),
        _rule("I8", C.DEFERRED_INTEREST, "B"),
        _rule("I9", C.ADMINISTRATIVE_EXPENSES, "admin_excess"),
        _rule("I10", C.RESIDUAL, "SUB"),
    )
    principal = (
        _rule("P1", C.NOTE_INTEREST, "A"),
        _rule("P2", C.COVERAGE_TEST_CURE, condition="coverage_fail:A", params={"group": "A"}),
        _rule("P3", C.NOTE_INTEREST, "B", condition="controlling_class:B"),
        _rule("P4", C.COVERAGE_TEST_CURE, condition="coverage_fail:AB", params={"group": "AB"}),
        _rule("P5", C.NOTE_PRINCIPAL, condition="redemption_date", params={"sequence": True}),
        _rule("P6", C.REINVESTMENT, condition="in_reinvestment_period"),
        _rule(
            "P7", C.NOTE_PRINCIPAL, condition="after_reinvestment_period", params={"sequence": True}
        ),
        _rule("P8", C.RESIDUAL, "SUB"),
    )
    enforcement = (
        _rule("E1", C.NOTE_INTEREST, "A"),
        _rule("E2", C.NOTE_PRINCIPAL, "A"),
        _rule("E3", C.NOTE_INTEREST, "B"),
        _rule("E4", C.DEFERRED_INTEREST, "B"),
        _rule("E5", C.NOTE_PRINCIPAL, "B"),
        _rule("E6", C.RESIDUAL, "SUB"),
    )
    kwargs: dict[str, object] = {
        "deal_id": "tiny",
        "issuer_name": "Tiny Synthetic CLO",
        "closing_date": date(2025, 1, 1),
        "first_payment_date": date(2025, 4, 1),
        "payment_frequency_months": 3,
        "payment_day": 1,
        "determination_offset_business_days": None,
        "reinvestment_period_end": date(2025, 7, 1),
        "stated_maturity": date(2027, 1, 1),
        "tranches": (
            TrancheTerms(
                "A",
                1,
                80_000_000.0,
                spread_bps=100.0,
                day_count=ACT360,
                is_deferrable=False,
                reference_rate_floor=0.0,
            ),
            TrancheTerms(
                "B",
                2,
                10_000_000.0,
                spread_bps=200.0,
                day_count=ACT360,
                is_deferrable=True,
                reference_rate_floor=0.0,
            ),
            TrancheTerms("SUB", 3, 15_000_000.0, is_subordinated=True),
        ),
        "oc_tests": (
            OCTest("Class A OC", "A", 1.20, "tiny", classes=("A",), group="A"),
            OCTest("Class A/B OC", "B", 1.10, "tiny", classes=("A", "B"), group="AB"),
        ),
        "ic_tests": (ICTest("Class A IC", "A", 1.20, "tiny", classes=("A",), group="A"),),
        "fees": FeeTerms(0.0, 0.0, 0.0, 0.0),
        "collateral_terms": CollateralTerms(0.075, 0.80, 0.85, 3.0, 100_000_000.0),
        "interest_rules": interest,
        "principal_rules": principal,
        "enforcement_rules": enforcement,
        "note_payment_sequence": nps,
    }
    kwargs.update(overrides)
    return DealTerms(**kwargs)  # type: ignore[arg-type]


def make_loan(
    loan_id: str = "L1",
    par: float = 1_000_000.0,
    spread_bps: float = 350.0,
    floor: float | None = 0.01,
    maturity: date = date(2026, 12, 1),
    rating: str = "B",
    recovery: float = 0.5,
    obligor: str | None = None,
    industry: str = "Software",
    price: float = 1.0,
) -> Loan:
    """A synthetic floating-rate loan."""
    terms = LoanTerms(
        loan_id=loan_id,
        obligor=obligor or f"Obligor {loan_id}",
        original_par=par,
        maturity_date=maturity,
        spread_bps=spread_bps,
        reference_rate_floor=floor,
        day_count=ACT360,
        industry=industry,
        rating_sp=rating,
        rating_fitch=rating,
        lien="first_lien",
        country="US",
        purchase_price=price,
        agency_recovery_rate=recovery,
    )
    return Loan(terms, LoanState(current_par=par, market_price=1.0))


def make_state(terms: DealTerms, pool: CollateralPool) -> TransactionState:
    """Closing state for ``terms`` with ``pool``."""
    return TransactionState(
        as_of_date=terms.require("closing_date"),
        period=0,
        pool=pool,
        capital_structure=CapitalStructure(Tranche(t) for t in terms.tranches),
        accounts=TransactionAccounts(),
        in_reinvestment_period=True,
    )


def make_scenario(**overrides: object) -> ScenarioAssumptions:
    """Zero-credit-event scenario with flat 3% Benchmark (override as needed)."""
    kwargs: dict[str, object] = {
        "name": "tiny",
        "cpr": 0.0,
        "cdr": 0.0,
        "recovery_rate": 0.6,
        "recovery_lag_months": 0,
        "reference_rate_curve": (0.03,),
        "reinvestment_price": 1.0,
        "reinvestment_spread_bps": 400.0,
        "reinvestment_term_years": 1.0,
        "performing_price": 1.0,
        "liquidation_price": 1.0,
    }
    kwargs.update(overrides)
    return ScenarioAssumptions(**kwargs)  # type: ignore[arg-type]


@pytest.fixture
def tiny_terms() -> DealTerms:
    """Tiny hand-computable deal terms."""
    return make_tiny_terms()
