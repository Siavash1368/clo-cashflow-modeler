"""Regression against sourced baselines.

Trustee-report reconciliation is blocked: no authentic MFIC Bethesda CLO 2
trustee report is public. The only external transaction-level data points
(sponsor-reported note balances) are checked in
tests/integration/test_engine_integration.py::test_public_balance_reference.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.regression


@pytest.mark.skip(
    reason="Blocked: no authentic MFIC Bethesda CLO 2 trustee report in the source register"
)
def test_period_balances_match_trustee_report() -> None: ...
