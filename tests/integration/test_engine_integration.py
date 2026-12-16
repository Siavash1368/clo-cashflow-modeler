"""Integration tests for the composed engine — tracked, NOT YET WRITTEN."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.integration


@pytest.mark.skip(reason="Phase 7: CLOEngine.step/run not implemented (docs/METHOD_REGISTRY.md)")
def test_single_period_step_conserves_cash() -> None: ...


@pytest.mark.skip(reason="Phase 7: CLOEngine.run not implemented")
def test_full_run_terminates_at_maturity_or_redemption() -> None: ...
