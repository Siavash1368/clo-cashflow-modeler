"""Infrastructure: domain objects construct correctly and enforce structural invariants.

These tests use SYNTHETIC placeholder values purely to exercise object
structure. They make no claim about MFIC Bethesda CLO 2 terms.
"""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from clo_modeler.collateral import CollateralPool, Loan, LoanTerms
from clo_modeler.core import (
    DealTerms,
    RateType,
    ScenarioAssumptions,
    SourceReference,
    VerificationStatus,
    bps_to_decimal,
    decimal_to_bps,
    percent_to_decimal,
)
from clo_modeler.exceptions import StateIntegrityError, UnverifiedTermError
from clo_modeler.liabilities import CapitalStructure, Tranche, TrancheState, TrancheTerms

pytestmark = pytest.mark.infrastructure


def _loan(loan_id: str = "SYN-001") -> Loan:
    return Loan(
        LoanTerms(
            loan_id=loan_id,
            obligor="Synthetic",
            original_par=100.0,
            maturity_date=date(2030, 1, 1),
            spread_bps=300.0,
        )
    )


def test_unit_conversions() -> None:
    assert bps_to_decimal(150.0) == pytest.approx(0.015)
    assert decimal_to_bps(0.015) == pytest.approx(150.0)
    assert percent_to_decimal(5.25) == pytest.approx(0.0525)


def test_deal_terms_identity_only_is_valid_and_lists_tbd() -> None:
    terms = DealTerms(deal_id="d", issuer_name="Issuer")
    assert "closing_date" in terms.unverified_fields()
    with pytest.raises(UnverifiedTermError):
        terms.require("stated_maturity")


def test_deal_terms_are_immutable() -> None:
    terms = DealTerms(deal_id="d", issuer_name="Issuer")
    with pytest.raises(dataclasses.FrozenInstanceError):
        terms.issuer_name = "other"  # type: ignore[misc]
    with pytest.raises(TypeError):
        terms.sources["x"] = SourceReference("SRC-001")  # type: ignore[index]


def test_deal_terms_reject_misordered_dates() -> None:
    with pytest.raises(ValueError, match="precede"):
        DealTerms(
            deal_id="d",
            issuer_name="I",
            closing_date=date(2025, 2, 24),
            stated_maturity=date(2020, 1, 1),
        )


def test_verified_source_requires_section() -> None:
    with pytest.raises(ValueError):
        SourceReference("SRC-001", status=VerificationStatus.VERIFIED)


def test_scenario_rejects_percent_style_rates() -> None:
    with pytest.raises(ValueError):
        ScenarioAssumptions(name="bad", cdr=2.0)  # 2.0 would mean 200 %


def test_loan_terms_state_separation() -> None:
    loan = _loan()
    assert loan.state.current_par == loan.terms.original_par
    assert dataclasses.is_dataclass(loan.terms) and loan.terms.__dataclass_params__.frozen
    assert not loan.state.__dataclass_params__.frozen


def test_fixed_loan_cannot_carry_spread() -> None:
    with pytest.raises(ValueError):
        LoanTerms("SYN", "x", 1.0, date(2030, 1, 1), rate_type=RateType.FIXED, spread_bps=100.0)


def test_pool_container_operations() -> None:
    pool = CollateralPool([_loan("A"), _loan("B")])
    assert len(pool) == 2 and "A" in pool
    with pytest.raises(StateIntegrityError):
        pool.add_loan(_loan("A"))
    removed = pool.remove_loan("A")
    assert removed.loan_id == "A" and len(pool) == 1
    with pytest.raises(StateIntegrityError):
        pool.remove_loan("A")


def test_capital_structure_orders_by_rank() -> None:
    junior = Tranche(TrancheTerms("J", priority_rank=2), TrancheState(current_balance=10.0))
    senior = Tranche(TrancheTerms("S", priority_rank=1), TrancheState(current_balance=90.0))
    cs = CapitalStructure([junior, senior])
    assert [t.tranche_id for t in cs] == ["S", "J"]
    assert [t.tranche_id for t in cs.senior_to_or_pari("J")] == ["S", "J"]
    assert [t.tranche_id for t in cs.senior_to_or_pari("S")] == ["S"]


def test_tranche_requires_balance_source() -> None:
    with pytest.raises(ValueError, match="verified"):
        Tranche(TrancheTerms("X", priority_rank=1))
