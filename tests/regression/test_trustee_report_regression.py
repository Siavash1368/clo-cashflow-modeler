"""Regression against sourced baselines — blocked: no authentic trustee report obtained."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.regression


@pytest.mark.skip(
    reason="Blocked: no authentic MFIC Bethesda CLO 2 trustee report in the source register"
)
def test_period_balances_match_trustee_report() -> None: ...
