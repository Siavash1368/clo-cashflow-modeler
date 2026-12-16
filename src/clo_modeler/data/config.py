"""Pydantic schemas and safe loaders for deal and scenario YAML configuration.

These loaders are implemented infrastructure: they parse with
``yaml.safe_load`` and validate structure. They do **not** supply any
contractual value — every term field is optional and ``null`` means TBD.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from clo_modeler.exceptions import ConfigurationError


class Sourced(BaseModel):
    """A configuration value with its provenance.

    ``value`` stays ``None`` until verified. ``status`` mirrors
    :class:`clo_modeler.core.provenance.VerificationStatus`.
    """

    model_config = ConfigDict(extra="forbid")

    value: Any = None
    source: str | None = Field(default=None, description="Source register id, e.g. SRC-001")
    section: str | None = Field(default=None, description="Indenture section reference")
    status: str = "unverified"
    note: str | None = None

    @field_validator("status")
    @classmethod
    def _known_status(cls, v: str) -> str:
        allowed = {"unverified", "verified", "proxy", "synthetic", "assumption"}
        if v not in allowed:
            raise ValueError(f"status must be one of {sorted(allowed)}")
        return v

    @model_validator(mode="after")
    def _verified_needs_section(self) -> Sourced:
        if self.status == "verified" and (self.value is None or not self.section):
            raise ValueError("a verified value needs both a value and a section reference")
        return self


class TrancheConfig(BaseModel):
    """Tranche entry in a deal config (all contractual fields optional/TBD)."""

    model_config = ConfigDict(extra="forbid")

    tranche_id: str
    priority_rank: int = Field(ge=1)
    original_balance: Sourced = Sourced()
    rate_type: Sourced = Sourced()
    spread_bps: Sourced = Sourced()
    fixed_coupon: Sourced = Sourced()
    is_deferrable: Sourced = Sourced()


class DealConfig(BaseModel):
    """Schema for configs/deals/*.yaml."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    deal_id: str
    deal_name: str
    status: str = "under_development"
    identity: dict[str, Sourced] = Field(default_factory=dict)
    dates: dict[str, Sourced] = Field(default_factory=dict)
    tranches: list[TrancheConfig] = Field(default_factory=list)
    coverage_tests: dict[str, Sourced] = Field(default_factory=dict)
    collateral_quality_tests: dict[str, Sourced] = Field(default_factory=dict)
    concentration_limits: dict[str, Sourced] = Field(default_factory=dict)
    fees: dict[str, Sourced] = Field(default_factory=dict)
    sources: list[str] = Field(default_factory=list)

    def tbd_fields(self) -> list[str]:
        """Dotted paths of every field whose value is still ``None``."""
        out: list[str] = []
        for group in (
            "identity",
            "dates",
            "coverage_tests",
            "collateral_quality_tests",
            "concentration_limits",
            "fees",
        ):
            for key, item in getattr(self, group).items():
                if item.value is None:
                    out.append(f"{group}.{key}")
        for t in self.tranches:
            for key in ("original_balance", "rate_type", "spread_bps", "fixed_coupon",
                        "is_deferrable"):
                if getattr(t, key).value is None:
                    out.append(f"tranches.{t.tranche_id}.{key}")
        return out


class ScenarioConfig(BaseModel):
    """Schema for configs/scenarios/*.yaml. ``null`` = not yet chosen."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    name: str
    description: str = ""
    status: str = "template"
    cpr: float | None = Field(default=None, ge=0.0, le=1.0)
    cdr: float | None = Field(default=None, ge=0.0, le=1.0)
    recovery_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    recovery_lag_months: int | None = Field(default=None, ge=0)
    reference_rate: dict[str, Any] = Field(default_factory=dict)
    reinvestment: dict[str, Any] = Field(default_factory=dict)
    projection_start: date | None = None
    notes: list[str] = Field(default_factory=list)


def _read_yaml(path: Path) -> dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        raise ConfigurationError(f"configuration file not found: {path}")
    try:
        with path.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"invalid YAML in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigurationError(f"{path} must contain a YAML mapping at top level")
    return data


def load_deal_config(path: Path) -> DealConfig:
    """Safely parse and validate a deal configuration file."""
    try:
        return DealConfig.model_validate(_read_yaml(path))
    except ValidationError as exc:
        raise ConfigurationError(f"invalid deal config {path}:\n{exc}") from exc


def load_scenario_config(path: Path) -> ScenarioConfig:
    """Safely parse and validate a scenario configuration file."""
    try:
        return ScenarioConfig.model_validate(_read_yaml(path))
    except ValidationError as exc:
        raise ConfigurationError(f"invalid scenario config {path}:\n{exc}") from exc


__all__ = [
    "DealConfig",
    "ScenarioConfig",
    "Sourced",
    "TrancheConfig",
    "load_deal_config",
    "load_scenario_config",
]
