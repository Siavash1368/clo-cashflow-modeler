"""Configuration parsing, provenance and config -> domain conversion."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
import yaml

from clo_modeler.core import DealTerms
from clo_modeler.data.config import Sourced, load_deal_config, load_scenario_config
from clo_modeler.exceptions import ConfigurationError

pytestmark = pytest.mark.infrastructure


def test_mfic_config_values_are_verified_and_sourced(deal_config_path: Path) -> None:
    cfg = load_deal_config(deal_config_path)
    assert cfg.model_type == "transaction_specific"
    assert cfg.tbd_fields() == []
    assert set(cfg.status_counts()) == {"verified"}
    assert all(item.section for _, item in cfg.iter_sourced() if item.value is not None)
    assert (
        sum(t.original_balance.value for t in cfg.tranches) == 529_600_000
    )  # §2.3 authorised amount


@pytest.mark.financial
def test_mfic_domain_terms_match_indenture(deal_config_path: Path) -> None:
    """Spot checks against SRC-001 §1.1/§2.3 (values typed from the document)."""
    terms = DealTerms.from_config(load_deal_config(deal_config_path))
    assert terms.issuer_name == "MFIC Bethesda CLO 2 LLC"
    assert terms.closing_date == date(2025, 2, 24)
    assert terms.reinvestment_period_end == date(2029, 4, 23)
    assert terms.non_call_period_end == date(2027, 2, 24)
    assert terms.stated_maturity == date(2037, 1, 23)
    spreads = {t.tranche_id: t.spread_bps for t in terms.secured_tranches}
    assert spreads == {"A-1": 148, "A-2": 170, "B": 185, "C": 230, "D": 375}
    assert [t.tranche_id for t in terms.tranches if t.is_deferrable] == ["C", "D"]
    assert {t.group: t.threshold for t in terms.oc_tests} == {"A/B": 1.371, "C": 1.236, "D": 1.16}
    assert {t.group: t.threshold for t in terms.ic_tests} == {"A/B": 1.20, "C": 1.15, "D": 1.10}
    assert all(t.first_test_period == 2 for t in terms.ic_tests)
    assert terms.eod_par_test is not None and terms.eod_par_test.threshold == 1.025
    assert terms.fees is not None and terms.fees.senior_management_fee_bps == 0.0
    assert terms.sources["closing_date"].is_verified
    assert terms.tranche("A-1").sources["spread_bps"].section.startswith("§2.3")
    assert terms.note_payment_sequence[3] == ("interest", "C")
    assert terms.wal_test_limit(date(2029, 4, 23)) == 3.85
    assert terms.execution_issues() == []
    assert len(terms.unresolved_provisions) >= 15
    assert not any(p.blocking for p in terms.unresolved_provisions)


def test_illustrative_config_is_executable(illustrative_config_path: Path) -> None:
    terms = DealTerms.from_config(load_deal_config(illustrative_config_path))
    assert terms.model_type == "illustrative"
    assert terms.execution_issues() == []


def test_scenarios_parse_and_extend(repo_root: Path) -> None:
    scenarios = sorted((repo_root / "configs" / "scenarios").glob("*.yaml"))
    assert len(scenarios) >= 10
    for path in scenarios:
        cfg = load_scenario_config(path)
        assumptions = cfg.to_assumptions(40)
        assert len(assumptions.reference_rate_curve) == 40
    high = load_scenario_config(repo_root / "configs/scenarios/high_default.yaml")
    assert high.cdr == 0.06 and high.cpr == 0.15  # inherited from base
    down = load_scenario_config(repo_root / "configs/scenarios/rates_down.yaml").reference_curve(6)
    assert down[0] == pytest.approx(0.0375) and down[4] == pytest.approx(0.005)


def test_all_yaml_files_are_safe_loadable(repo_root: Path) -> None:
    for path in (repo_root / "configs").rglob("*.yaml"):
        with path.open(encoding="utf-8") as fh:
            assert isinstance(yaml.safe_load(fh), dict), path


def test_missing_and_unsafe_config_raise(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError):
        load_deal_config(tmp_path / "missing.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text("deal_id: !!python/object/apply:os.system ['echo hi']\n", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_deal_config(bad)


def test_verified_value_requires_section() -> None:
    with pytest.raises(ValueError, match="section"):
        Sourced(value=1, source="SRC-001", status="verified")


def test_unknown_keys_rejected(tmp_path: Path) -> None:
    p = tmp_path / "d.yaml"
    p.write_text(
        "deal_id: x\ndeal_name: X\ndates: {closing: {value: 2025-01-01}}\n", encoding="utf-8"
    )
    with pytest.raises(ConfigurationError, match="unknown dates keys"):
        load_deal_config(p)
