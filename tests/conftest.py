"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Absolute path of the repository root."""
    return REPO_ROOT


@pytest.fixture(scope="session")
def deal_config_path(repo_root: Path) -> Path:
    """Path of the MFIC Bethesda CLO 2 deal configuration template."""
    return repo_root / "configs" / "deals" / "mfic_bethesda_clo_2.yaml"
