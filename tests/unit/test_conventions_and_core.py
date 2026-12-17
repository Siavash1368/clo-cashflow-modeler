"""Financial: calendar arithmetic, rate conversions and core domain behaviour."""

from __future__ import annotations

from datetime import date

import pytest
from tests.conftest import make_scenario, make_tiny_terms

from clo_modeler.core import DayCountConvention as DC
from clo_modeler.core import PeriodCashflows, SourceReference, VerificationStatus
from clo_modeler.core.conventions import (
    add_months,
    annual_to_periodic_rate,
    next_business_day,
    periodic_to_annual_rate,
    subtract_business_days,
    year_fraction,
)
from clo_modeler.exceptions import MissingAssumptionError, UnverifiedTermError

pytestmark = pytest.mark.financial


@pytest.mark.parametrize(
    ("start", "end", "dc", "expected"),
    [
        (date(2025, 1, 1), date(2025, 4, 1), DC.ACT_360, 90 / 360),
        (date(2025, 2, 24), date(2025, 7, 23), DC.ACT_360, 149 / 360),
        (date(2025, 1, 1), date(2025, 4, 1), DC.ACT_365, 90 / 365),
        (date(2025, 1, 31), date(2025, 4, 30), DC.THIRTY_360, 90 / 360),
        (date(2025, 1, 15), date(2025, 7, 15), DC.THIRTY_360, 0.5),
        (date(2024, 2, 29), date(2024, 5, 31), DC.THIRTY_360, 90 / 360),
        (date(2023, 7, 1), date(2024, 7, 1), DC.ACT_ACT, 184 / 365 + 182 / 366),
        (date(2025, 4, 1), date(2025, 1, 1), DC.ACT_360, 0.0),
    ],
)
def test_year_fraction(start: date, end: date, dc: DC, expected: float) -> None:
    assert year_fraction(start, end, dc) == pytest.approx(expected)


def test_month_and_business_day_arithmetic() -> None:
    assert add_months(date(2025, 1, 31), 1) == date(2025, 2, 28)
    assert add_months(date(2025, 2, 24), 5, day=23) == date(2025, 7, 23)
    assert add_months(date(2025, 11, 23), 3) == date(2026, 2, 23)
    assert next_business_day(date(2026, 1, 24)) == date(2026, 1, 26)  # Saturday -> Monday
    assert subtract_business_days(date(2025, 7, 23), 10) == date(2025, 7, 9)


def test_cpr_smm_conversion_and_inverse() -> None:
    """SMM = 1 - 0.9^(1/12) = 1 - exp(-0.0087800) = 0.0087416; inverse recovers the CPR."""
    smm = annual_to_periodic_rate(0.10, 1 / 12)
    assert smm == pytest.approx(0.0087416, abs=1e-7)
    assert periodic_to_annual_rate(smm, 1 / 12) == pytest.approx(0.10)
    assert annual_to_periodic_rate(1.0, 0.25) == 1.0
    assert annual_to_periodic_rate(0.2, 0.0) == 0.0
    with pytest.raises(ValueError):
        annual_to_periodic_rate(1.5, 0.25)


def test_mfic_style_payment_schedule() -> None:
    terms = make_tiny_terms(
        closing_date=date(2025, 2, 24),
        first_payment_date=date(2025, 7, 23),
        payment_day=23,
        determination_offset_business_days=10,
        stated_maturity=date(2037, 1, 23),
        reinvestment_period_end=date(2029, 4, 23),
    )
    dates = terms.payment_dates()
    assert dates[0] == date(2025, 7, 23)
    assert dates[2] == date(2026, 1, 23)
    assert date(2027, 1, 25) in dates  # 2027-01-23 is a Saturday -> Monday
    assert dates[-1] == date(2037, 1, 23)
    assert len(dates) == 47
    assert terms.determination_date(date(2025, 7, 23)) == date(2025, 7, 9)


def test_deal_terms_require_and_verification() -> None:
    terms = make_tiny_terms()
    assert terms.require("closing_date") == date(2025, 1, 1)
    with pytest.raises(UnverifiedTermError, match="not verified"):
        terms.require("closing_date", verified=True)
    with pytest.raises(AttributeError):
        terms.require("not_a_field")
    assert terms.execution_issues() == []


def test_deal_terms_amendment_preserves_history() -> None:
    terms = make_tiny_terms()
    src = SourceReference("SRC-X", "Supplemental Indenture §1", status=VerificationStatus.VERIFIED)
    amended = terms.amend(
        version="2",
        description="RP extension",
        source=src,
        effective_date=date(2025, 6, 1),
        reinvestment_period_end=date(2026, 1, 1),
    )
    assert terms.reinvestment_period_end == date(2025, 7, 1) and terms.version == "1"
    assert amended.reinvestment_period_end == date(2026, 1, 1)
    assert amended.amendments[-1].changed_fields == ("reinvestment_period_end",)
    assert amended.sources["reinvestment_period_end"].is_verified
    with pytest.raises(ValueError):
        terms.amend(version="1", description="same version")


def test_nested_collections_are_immutable() -> None:
    terms = make_tiny_terms()
    with pytest.raises(TypeError):
        terms.concentration_limits["x"] = 1.0  # type: ignore[index]
    with pytest.raises(TypeError):
        terms.interest_rules[0].params["group"] = "x"  # type: ignore[index]
    assert isinstance(terms.tranches, tuple)


def test_transaction_specific_requires_sources() -> None:
    terms = make_tiny_terms(model_type="transaction_specific")
    issues = make_tiny_terms(
        model_type="transaction_specific",
        interest_rules=tuple(
            r.__class__(
                r.step_id,
                r.description,
                r.category,
                r.payee,
                None,
                r.condition,
                None,
                None,
                r.params,
            )
            for r in terms.interest_rules
        ),
    ).execution_issues()
    assert any("lacks a source section" in i for i in issues)


def test_scenario_accessors_and_isolation() -> None:
    sc = make_scenario(cdr_vector=(0.01, 0.05), reference_rate_curve=(0.03, 0.04))
    assert sc.cdr_for(1) == 0.01 and sc.cdr_for(7) == 0.05
    assert sc.reference_rate(9) == 0.04
    other = sc.with_overrides(cdr=0.5)
    assert sc.cdr == 0.0 and other.cdr == 0.5
    with pytest.raises(MissingAssumptionError):
        make_scenario(cpr=None).cpr_for(1)
    with pytest.raises(ValueError, match="percentage"):
        make_scenario(reference_rate_curve=(3.75,))


def test_period_cashflows_identity() -> None:
    p = PeriodCashflows(
        period=1,
        opening_cash=10.0,
        interest_proceeds={"i": 90.0},
        principal_proceeds={"p": 100.0},
        fees_paid={"f": 5.0},
        tranche_interest_paid={"A": 60.0},
        tranche_principal_paid={"A": 100.0},
        subordinated_distributions=30.0,
        closing_cash=5.0,
    )
    assert p.total_sources() == pytest.approx(200.0)
    assert p.total_uses() == pytest.approx(200.0)
