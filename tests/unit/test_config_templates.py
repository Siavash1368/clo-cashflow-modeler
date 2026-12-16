"""Infrastructure: configuration templates parse safely and contain no invented terms."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
import yaml

from clo_modeler.data.config import (
    Sourced,
    load_deal_config,
    load_scenario_config,
)
from clo_modeler.exceptions import ConfigurationError

pytestmark = pytest.mark.infrastructure


def test_deal_config_parses(deal_config_path: Path) -> None:
    cfg = load_deal_config(deal_config_path)
    assert cfg.deal_id == "mfic_bethesda_clo_2"
    assert cfg.identity["issuer"].value == "MFIC Bethesda CLO 2 LLC"
    assert cfg.dates["closing_date"].value == date(2025, 2, 24)


def test_deal_config_has_no_verified_values_yet(deal_config_path: Path) -> None:
    """Nothing may be marked verified until read from the indenture with a section."""
    cfg = load_deal_config(deal_config_path)
    groups = [
        cfg.identity,
        cfg.dates,
        cfg.coverage_tests,
        cfg.collateral_quality_tests,
        cfg.concentration_limits,
        cfg.fees,
    ]
    statuses = {item.status for g in groups for item in g.values()}
    assert "verified" not in statuses
    assert cfg.tranches == []
    assert len(cfg.tbd_fields()) > 0


@pytest.mark.parametrize("name", ["baseline", "stress"])
def test_scenario_templates_parse(repo_root: Path, name: str) -> None:
    cfg = load_scenario_config(repo_root / "configs" / "scenarios" / f"{name}.yaml")
    assert cfg.name == name
    # Assumptions are deliberately unselected in the templates.
    assert cfg.cpr is None and cfg.cdr is None and cfg.recovery_rate is None


def test_all_yaml_files_are_safe_loadable(repo_root: Path) -> None:
    for path in (repo_root / "configs").rglob("*.yaml"):
        with path.open(encoding="utf-8") as fh:
            assert isinstance(yaml.safe_load(fh), dict), path


def test_missing_config_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError):
        load_deal_config(tmp_path / "missing.yaml")


def test_unsafe_yaml_tag_is_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("deal_id: !!python/object/apply:os.system ['echo hi']\n", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_deal_config(bad)


def test_verified_value_requires_section() -> None:
    with pytest.raises(ValueError, match="section"):
        Sourced(value=1, source="SRC-001", status="verified")
