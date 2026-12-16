"""Financial behaviour tests — tracked, NOT YET WRITTEN.

Each test below is explicitly skipped. It exists so the test inventory matches
docs/METHOD_REGISTRY.md and so ``pytest -ra`` reports outstanding model work.
Replace the skip with a real test (independent expected value, sourced inputs)
when the method is implemented.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.financial

NOT_STARTED = "NOT STARTED — financial logic not implemented (see docs/METHOD_REGISTRY.md)"


@pytest.mark.skip(reason=f"Phase 2: Loan.accrue_interest — {NOT_STARTED}")
def test_loan_interest_accrual_matches_hand_calculation() -> None: ...


@pytest.mark.skip(reason=f"Phase 2: Loan.apply_prepayment — {NOT_STARTED}")
def test_loan_prepayment_reduces_par_and_caps_at_balance() -> None: ...


@pytest.mark.skip(reason=f"Phase 2: Loan.apply_default / receive_recovery — {NOT_STARTED}")
def test_loan_default_and_recovery_roll_forward() -> None: ...


@pytest.mark.skip(reason=f"Phase 2: CollateralPool.calculate_par_balance — {NOT_STARTED}")
def test_pool_par_balance_follows_indenture_definition() -> None: ...


@pytest.mark.skip(reason=f"Phase 3: Tranche interest/principal — {NOT_STARTED}")
def test_tranche_interest_due_and_payment_application() -> None: ...


@pytest.mark.skip(reason=f"Phase 4: OCTest / ICTest — {NOT_STARTED}")
def test_coverage_ratios_against_worked_example() -> None: ...


@pytest.mark.skip(reason=f"Phase 4: PortfolioMetrics — {NOT_STARTED}")
def test_portfolio_metrics_against_worked_example() -> None: ...


@pytest.mark.skip(reason=f"Phase 5: InterestWaterfall.execute — {NOT_STARTED}")
def test_interest_waterfall_conserves_cash_and_respects_priority() -> None: ...


@pytest.mark.skip(reason=f"Phase 5: PrincipalWaterfall.execute — {NOT_STARTED}")
def test_principal_waterfall_sequential_paydown() -> None: ...


@pytest.mark.skip(reason=f"Phase 6: ReinvestmentManager — {NOT_STARTED}")
def test_reinvestment_period_and_purchase_criteria() -> None: ...
