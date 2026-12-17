"""Pydantic schemas, safe loaders and config -> domain conversion.

Configuration files (``configs/deals/*.yaml``, ``configs/scenarios/*.yaml``) are
parsed with ``yaml.safe_load`` and validated here. Every contractual value in a
deal file is wrapped in :class:`Sourced` (value + source id + section +
verification status). :func:`build_domain_terms` performs the explicit
conversion into immutable domain objects (:class:`DealTerms`,
:class:`TrancheTerms`, :class:`OCTest`, :class:`PaymentRule`, ...): Pydantic
wrappers never leak into the financial engine.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from clo_modeler.core.conventions import DayCountConvention, RateType
from clo_modeler.core.provenance import SourceReference, VerificationStatus
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.exceptions import ConfigurationError

if TYPE_CHECKING:
    from clo_modeler.core.terms import DealTerms

STATUSES = {"unverified", "verified", "proxy", "synthetic", "assumption"}
DATE_KEYS = {
    "closing_date",
    "first_payment_date",
    "payment_frequency_months",
    "payment_day",
    "determination_offset_business_days",
    "effective_date",
    "reinvestment_period_end",
    "non_call_period_end",
    "stated_maturity",
}
FEE_KEYS = {
    "admin_expense_cap_bps",
    "admin_expense_cap_fixed_annual",
    "senior_management_fee_bps",
    "subordinated_management_fee_bps",
    "incentive_fee_pct",
    "incentive_fee_hurdle_irr",
}
COLLATERAL_KEYS = {
    "ccc_excess_threshold",
    "discount_threshold_high_rating",
    "discount_threshold_low_rating",
    "defaulted_zero_after_years",
    "target_initial_par",
}


class Sourced(BaseModel):
    """A configuration value with its provenance.

    ``value`` stays ``None`` until known. ``status`` mirrors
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
        if v not in STATUSES:
            raise ValueError(f"status must be one of {sorted(STATUSES)}")
        return v

    @model_validator(mode="after")
    def _verified_needs_section(self) -> Sourced:
        if self.status == "verified" and (self.value is None or not self.section):
            raise ValueError("a verified value needs both a value and a section reference")
        return self

    def reference(self, default_document: str = "UNSPECIFIED") -> SourceReference:
        """Domain :class:`SourceReference` for this value."""
        return SourceReference.from_sourced(self, default_document)


class TrancheConfig(BaseModel):
    """Tranche entry in a deal config (contractual fields wrapped in ``Sourced``)."""

    model_config = ConfigDict(extra="forbid")

    tranche_id: str
    priority_rank: int = Field(ge=1)
    original_balance: Sourced = Sourced()
    rate_type: Sourced = Sourced()
    spread_bps: Sourced = Sourced()
    fixed_coupon: Sourced = Sourced()
    is_deferrable: Sourced = Sourced()
    day_count: Sourced = Sourced()
    reference_rate_floor: Sourced = Sourced()
    stated_maturity: Sourced = Sourced()
    is_subordinated: bool = False


class CoverageTestConfig(BaseModel):
    """One OC or IC test."""

    model_config = ConfigDict(extra="forbid")

    name: str
    group: str
    tranche_id: str
    classes: list[str]
    threshold: Sourced = Sourced()
    first_test_period: int = Field(default=1, ge=1)


class CoverageConfig(BaseModel):
    """OC and IC test lists."""

    model_config = ConfigDict(extra="forbid")

    oc: list[CoverageTestConfig] = Field(default_factory=list)
    ic: list[CoverageTestConfig] = Field(default_factory=list)


class EoDParConfig(BaseModel):
    """Event of Default par-ratio test."""

    model_config = ConfigDict(extra="forbid")

    tranche_id: str
    threshold: Sourced = Sourced()


class RuleConfig(BaseModel):
    """One Priority of Payments clause."""

    model_config = ConfigDict(extra="forbid")

    step_id: str
    description: str
    category: str
    payee: str | None = None
    condition: str | None = None
    pro_rata_group: str | None = None
    cap: float | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    source: str | None = None
    section: str | None = None
    status: str = "unverified"

    @field_validator("status")
    @classmethod
    def _known_status(cls, v: str) -> str:
        if v not in STATUSES:
            raise ValueError(f"status must be one of {sorted(STATUSES)}")
        return v


class WaterfallConfig(BaseModel):
    """The three Priorities of Payments."""

    model_config = ConfigDict(extra="forbid")

    interest: list[RuleConfig] = Field(default_factory=list)
    principal: list[RuleConfig] = Field(default_factory=list)
    enforcement: list[RuleConfig] = Field(default_factory=list)


class UnresolvedConfig(BaseModel):
    """A provision identified in the documents but not modeled."""

    model_config = ConfigDict(extra="forbid")

    provision: str
    section: str | None = None
    treatment: str = ""
    blocking: bool = False


class CollateralSourceConfig(BaseModel):
    """Where the collateral tape comes from and what it is."""

    model_config = ConfigDict(extra="forbid")

    path: str | None = None
    provenance: str = "synthetic"
    description: str = ""


class DealConfig(BaseModel):
    """Schema for configs/deals/*.yaml (schema_version 2)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 2
    deal_id: str
    deal_name: str
    model_type: str = "illustrative"
    status: str = "under_development"
    version: str = "1"
    identity: dict[str, Sourced] = Field(default_factory=dict)
    dates: dict[str, Sourced] = Field(default_factory=dict)
    tranches: list[TrancheConfig] = Field(default_factory=list)
    coverage_tests: CoverageConfig = Field(default_factory=CoverageConfig)
    event_of_default: EoDParConfig | None = None
    fees: dict[str, Sourced] = Field(default_factory=dict)
    collateral_terms: dict[str, Sourced] = Field(default_factory=dict)
    collateral_quality_tests: dict[str, Sourced] = Field(default_factory=dict)
    concentration_limits: dict[str, Sourced] = Field(default_factory=dict)
    wal_test_schedule: Sourced = Sourced()
    note_payment_sequence: Sourced = Sourced()
    waterfalls: WaterfallConfig = Field(default_factory=WaterfallConfig)
    unresolved_provisions: list[UnresolvedConfig] = Field(default_factory=list)
    collateral: CollateralSourceConfig = Field(default_factory=CollateralSourceConfig)
    sources: list[str] = Field(default_factory=list)

    @field_validator("model_type")
    @classmethod
    def _model_type(cls, v: str) -> str:
        if v not in {"transaction_specific", "illustrative"}:
            raise ValueError("model_type must be 'transaction_specific' or 'illustrative'")
        return v

    @model_validator(mode="after")
    def _known_keys(self) -> DealConfig:
        for group, allowed in (
            ("dates", DATE_KEYS),
            ("fees", FEE_KEYS),
            ("collateral_terms", COLLATERAL_KEYS),
        ):
            unknown = set(getattr(self, group)) - allowed
            if unknown:
                raise ValueError(f"unknown {group} keys: {sorted(unknown)}")
        return self

    def iter_sourced(self) -> list[tuple[str, Sourced]]:
        """Every ``Sourced`` value with its dotted path."""
        out: list[tuple[str, Sourced]] = []
        for group in (
            "identity",
            "dates",
            "fees",
            "collateral_terms",
            "collateral_quality_tests",
            "concentration_limits",
        ):
            for key, item in getattr(self, group).items():
                out.append((f"{group}.{key}", item))
        for t in self.tranches:
            for key in (
                "original_balance",
                "rate_type",
                "spread_bps",
                "fixed_coupon",
                "is_deferrable",
                "day_count",
                "reference_rate_floor",
                "stated_maturity",
            ):
                out.append((f"tranches.{t.tranche_id}.{key}", getattr(t, key)))
        for kind in ("oc", "ic"):
            for test in getattr(self.coverage_tests, kind):
                out.append((f"coverage_tests.{kind}.{test.name}", test.threshold))
        if self.event_of_default is not None:
            out.append(("event_of_default.threshold", self.event_of_default.threshold))
        out.append(("wal_test_schedule", self.wal_test_schedule))
        out.append(("note_payment_sequence", self.note_payment_sequence))
        return out

    def tbd_fields(self) -> list[str]:
        """Dotted paths of every field whose value is still ``None``.

        Tranche coupon fields that do not apply (``fixed_coupon`` on a floating
        class, coupons on subordinated notes) are not reported.
        """
        out = []
        for path, item in self.iter_sourced():
            if item.value is not None:
                continue
            parts = path.split(".")
            if parts[0] == "tranches":
                tranche = next(t for t in self.tranches if t.tranche_id == parts[1])
                rate_type = tranche.rate_type.value or "floating"
                not_applicable = (
                    (parts[2] == "fixed_coupon" and rate_type == "floating")
                    or (parts[2] == "spread_bps" and rate_type == "fixed")
                    or (
                        tranche.is_subordinated
                        and parts[2]
                        in {"spread_bps", "fixed_coupon", "is_deferrable", "day_count",
                            "reference_rate_floor", "rate_type"}
                    )
                )
                if not_applicable:
                    continue
            out.append(path)
        return out

    def status_counts(self) -> dict[str, int]:
        """Number of populated values per verification status."""
        counts: dict[str, int] = {}
        for _, item in self.iter_sourced():
            if item.value is not None:
                counts[item.status] = counts.get(item.status, 0) + 1
        return counts


class ScenarioConfig(BaseModel):
    """Schema for configs/scenarios/*.yaml. ``null`` = not yet chosen.

    ``reference_rate`` forms: ``{type: flat, level}``, ``{type: curve, values}``,
    ``{type: ramp, start, end, periods}``; an optional ``shift`` (decimal) is
    added to every value and ``floor`` applied afterwards.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 2
    name: str
    description: str = ""
    status: str = "assumption"
    extends: str | None = None
    cpr: float | None = Field(default=None, ge=0.0, le=1.0)
    cdr: float | None = Field(default=None, ge=0.0, le=1.0)
    cpr_vector: list[float] = Field(default_factory=list)
    cdr_vector: list[float] = Field(default_factory=list)
    recovery_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    recovery_lag_months: int | None = Field(default=None, ge=0)
    reference_rate: dict[str, Any] = Field(default_factory=dict)
    reinvestment: dict[str, Any] = Field(default_factory=dict)
    pricing: dict[str, float] = Field(default_factory=dict)
    expenses: dict[str, float] = Field(default_factory=dict)
    lifecycle: dict[str, Any] = Field(default_factory=dict)
    default_mode: str = "deterministic"
    seed: int = 20250224
    ccc_migration_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    projection_start: date | None = None
    tags: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    def reference_curve(self, n_periods: int = 60) -> tuple[float, ...]:
        """Materialise the reference-rate curve for ``n_periods`` payment periods."""
        spec = self.reference_rate
        kind = spec.get("type")
        if kind is None:
            return ()
        if kind == "flat":
            values = [float(spec["level"])] * n_periods
        elif kind == "curve":
            values = [float(v) for v in spec["values"]]
        elif kind == "ramp":
            start, end, periods = float(spec["start"]), float(spec["end"]), int(spec["periods"])
            values = [
                start + (end - start) * min(k, periods) / periods for k in range(n_periods)
            ]
        else:
            raise ConfigurationError(f"unknown reference_rate type {kind!r}")
        shift = float(spec.get("shift", 0.0))
        floor = spec.get("floor")
        values = [v + shift for v in values]
        if floor is not None:
            values = [max(v, float(floor)) for v in values]
        return tuple(values)

    def to_assumptions(self, n_periods: int = 60) -> ScenarioAssumptions:
        """Explicitly convert to the immutable domain :class:`ScenarioAssumptions`."""
        r, p, e, life = self.reinvestment, self.pricing, self.expenses, self.lifecycle
        return ScenarioAssumptions(
            name=self.name,
            cpr=self.cpr,
            cdr=self.cdr,
            recovery_rate=self.recovery_rate,
            recovery_lag_months=self.recovery_lag_months,
            reference_rate_curve=self.reference_curve(n_periods),
            reinvestment_price=r.get("price"),
            reinvestment_spread_bps=r.get("spread_bps"),
            reinvestment_term_years=r.get("term_years"),
            reinvestment_floor=float(r.get("floor", 0.0)),
            reinvestment_rating=str(r.get("rating", "B")),
            reinvestment_recovery_rate=float(r.get("recovery_rate", 0.45)),
            cpr_vector=tuple(self.cpr_vector),
            cdr_vector=tuple(self.cdr_vector),
            default_mode=self.default_mode,
            seed=self.seed,
            ccc_migration_rate=self.ccc_migration_rate,
            performing_price=float(p.get("performing_price", 1.0)),
            ccc_price=float(p.get("ccc_price", 0.75)),
            defaulted_price=float(p.get("defaulted_price", 0.40)),
            liquidation_price=float(p.get("liquidation_price", 1.0)),
            admin_expenses_annual=float(e.get("admin_expenses_annual", 0.0)),
            taxes_per_period=float(e.get("taxes_per_period", 0.0)),
            optional_redemption_date=life.get("optional_redemption_date"),
            accelerate_on_eod=bool(life.get("accelerate_on_eod", True)),
            reinvestment_period_end_override=life.get("reinvestment_period_end_override"),
            manager_reinvests=bool(life.get("manager_reinvests", True)),
            rating_confirmation_failure=bool(life.get("rating_confirmation_failure", False)),
            supplemental_reserve_per_period=float(life.get("supplemental_reserve_per_period", 0.0)),
            description=self.description,
            tags=tuple(self.tags),
        )


# ------------------------------------------------------------------- loading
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


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_deal_config(path: Path) -> DealConfig:
    """Safely parse and validate a deal configuration file."""
    try:
        return DealConfig.model_validate(_read_yaml(path))
    except ValidationError as exc:
        raise ConfigurationError(f"invalid deal config {path}:\n{exc}") from exc


def load_scenario_config(path: Path) -> ScenarioConfig:
    """Safely parse and validate a scenario file (resolving ``extends``)."""
    path = Path(path)
    data = _read_yaml(path)
    parent = data.get("extends")
    if parent:
        base = _read_yaml(path.parent / str(parent))
        base.pop("extends", None)
        base.pop("name", None)
        base.pop("description", None)
        base.pop("tags", None)
        data = _deep_merge(base, data)
    try:
        return ScenarioConfig.model_validate(data)
    except ValidationError as exc:
        raise ConfigurationError(f"invalid scenario config {path}:\n{exc}") from exc


# ---------------------------------------------------------- domain conversion
def _ref(item: Sourced) -> SourceReference:
    return item.reference()


def _as_date(value: Any) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def build_domain_terms(cls: type[DealTerms], config: DealConfig) -> DealTerms:
    """Convert a validated :class:`DealConfig` into immutable :class:`DealTerms`.

    Every ``Sourced`` value is unwrapped; its provenance becomes a
    :class:`SourceReference` in the relevant ``sources`` mapping. Missing
    values stay ``None`` (TBD). Called by :meth:`DealTerms.from_config`.
    """
    from clo_modeler.core.terms import (
        CollateralTerms,
        EventOfDefaultParTest,
        FeeTerms,
        UnresolvedProvision,
    )
    from clo_modeler.coverage.ic import ICTest
    from clo_modeler.coverage.oc import OCTest
    from clo_modeler.liabilities.tranche import TrancheTerms
    from clo_modeler.waterfall.rules import PaymentCategory, PaymentRule

    sources: dict[str, SourceReference] = {}

    issuer = config.identity.get("issuer")
    issuer_name = str(issuer.value) if issuer and issuer.value else config.deal_name
    if issuer is not None and issuer.value is not None:
        sources["issuer_name"] = _ref(issuer)

    dates: dict[str, Any] = {}
    for key in DATE_KEYS:
        item = config.dates.get(key)
        if item is None or item.value is None:
            dates[key] = None
            continue
        value = item.value
        if key in {"payment_frequency_months", "payment_day", "determination_offset_business_days"}:
            value = int(value)
        else:
            value = _as_date(value)
        dates[key] = value
        sources[key] = _ref(item)

    tranches = []
    for t in config.tranches:
        t_sources = {
            key: _ref(getattr(t, key))
            for key in (
                "original_balance",
                "rate_type",
                "spread_bps",
                "fixed_coupon",
                "is_deferrable",
                "day_count",
                "reference_rate_floor",
                "stated_maturity",
            )
            if getattr(t, key).value is not None
        }
        tranches.append(
            TrancheTerms(
                tranche_id=t.tranche_id,
                priority_rank=t.priority_rank,
                original_balance=(
                    float(t.original_balance.value) if t.original_balance.value is not None else None
                ),
                rate_type=RateType(t.rate_type.value or "floating"),
                spread_bps=float(t.spread_bps.value) if t.spread_bps.value is not None else None,
                fixed_coupon=(
                    float(t.fixed_coupon.value) if t.fixed_coupon.value is not None else None
                ),
                day_count=DayCountConvention(t.day_count.value) if t.day_count.value else None,
                is_deferrable=(
                    bool(t.is_deferrable.value) if t.is_deferrable.value is not None else None
                ),
                is_subordinated=t.is_subordinated,
                stated_maturity=_as_date(t.stated_maturity.value),
                reference_rate_floor=(
                    float(t.reference_rate_floor.value)
                    if t.reference_rate_floor.value is not None
                    else None
                ),
                sources=t_sources,
            )
        )
    if config.tranches:
        sources["tranches"] = SourceReference(
            config.tranches[0].original_balance.source or "UNSPECIFIED",
            config.tranches[0].original_balance.section,
            status=VerificationStatus(config.tranches[0].original_balance.status),
        )

    def _tests(kind: str) -> list[Any]:
        out: list[Any] = []
        for tc in getattr(config.coverage_tests, kind):
            threshold = float(tc.threshold.value) if tc.threshold.value is not None else None
            section = tc.threshold.section if tc.threshold.status == "verified" else None
            label = tc.threshold.section if tc.threshold.section else None
            test_cls = OCTest if kind == "oc" else ICTest
            out.append(
                test_cls(
                    name=tc.name,
                    tranche_id=tc.tranche_id,
                    threshold=threshold,
                    source_section=section if config.model_type == "transaction_specific" else label,
                    classes=tuple(tc.classes),
                    group=tc.group,
                    first_test_period=tc.first_test_period,
                )
            )
        return out

    oc_tests, ic_tests = _tests("oc"), _tests("ic")
    if oc_tests or ic_tests:
        first = (config.coverage_tests.oc or config.coverage_tests.ic)[0].threshold
        sources["oc_tests"] = _ref(first)
        sources["ic_tests"] = _ref(
            (config.coverage_tests.ic or config.coverage_tests.oc)[0].threshold
        )

    eod = None
    if config.event_of_default is not None and config.event_of_default.threshold.value is not None:
        eod = EventOfDefaultParTest(
            tranche_id=config.event_of_default.tranche_id,
            threshold=float(config.event_of_default.threshold.value),
            source_section=config.event_of_default.threshold.section,
        )
        sources["eod_par_test"] = _ref(config.event_of_default.threshold)

    def _sourced_group(group: dict[str, Sourced]) -> tuple[dict[str, Any], dict[str, SourceReference]]:
        values = {k: (float(v.value) if v.value is not None else None) for k, v in group.items()}
        refs = {k: _ref(v) for k, v in group.items() if v.value is not None}
        return values, refs

    fee_values, fee_refs = _sourced_group(config.fees)
    fees = FeeTerms(**fee_values, sources=fee_refs) if config.fees else None
    if fees is not None:
        sources["fees"] = next(iter(fee_refs.values()), SourceReference("UNSPECIFIED"))
    coll_values, coll_refs = _sourced_group(config.collateral_terms)
    collateral_terms = (
        CollateralTerms(**coll_values, sources=coll_refs) if config.collateral_terms else None
    )
    if collateral_terms is not None:
        sources["collateral_terms"] = next(iter(coll_refs.values()), SourceReference("UNSPECIFIED"))

    concentration = {
        k: float(v.value) for k, v in config.concentration_limits.items() if v.value is not None
    }
    if concentration:
        sources["concentration_limits"] = _ref(next(iter(config.concentration_limits.values())))
    quality = {
        k: float(v.value) for k, v in config.collateral_quality_tests.items() if v.value is not None
    }
    if quality:
        sources["quality_tests"] = _ref(next(iter(config.collateral_quality_tests.values())))

    wal_schedule: tuple[tuple[date, float], ...] = ()
    if config.wal_test_schedule.value:
        wal_schedule = tuple(
            (_as_date(d) or date.min, float(v)) for d, v in config.wal_test_schedule.value
        )
        sources["wal_test_schedule"] = _ref(config.wal_test_schedule)
    nps: tuple[tuple[str, str], ...] = ()
    if config.note_payment_sequence.value:
        nps = tuple((str(a), str(t)) for a, t in config.note_payment_sequence.value)
        sources["note_payment_sequence"] = _ref(config.note_payment_sequence)

    def _rules(items: list[RuleConfig]) -> tuple[PaymentRule, ...]:
        rules = []
        for rc in items:
            verified = rc.status == "verified" and rc.section
            section = rc.section if (verified or config.model_type == "illustrative") else None
            rules.append(
                PaymentRule(
                    step_id=rc.step_id,
                    description=rc.description,
                    category=PaymentCategory(rc.category),
                    payee=rc.payee,
                    cap=rc.cap,
                    condition=rc.condition,
                    pro_rata_group=rc.pro_rata_group,
                    source_section=section,
                    params=rc.params,
                )
            )
        return tuple(rules)

    interest_rules = _rules(config.waterfalls.interest)
    principal_rules = _rules(config.waterfalls.principal)
    enforcement_rules = _rules(config.waterfalls.enforcement)
    for name, items in (
        ("interest_rules", config.waterfalls.interest),
        ("principal_rules", config.waterfalls.principal),
        ("enforcement_rules", config.waterfalls.enforcement),
    ):
        if items:
            statuses = {rc.status for rc in items}
            status = "verified" if statuses == {"verified"} else "unverified"
            sources[name] = SourceReference(
                items[0].source or "UNSPECIFIED",
                items[0].section if status == "verified" else None,
                status=VerificationStatus(status),
            )

    unresolved = tuple(
        UnresolvedProvision(u.provision, u.section, u.treatment, u.blocking)
        for u in config.unresolved_provisions
    )

    return cls(
        deal_id=config.deal_id,
        issuer_name=issuer_name,
        closing_date=dates["closing_date"],
        first_payment_date=dates["first_payment_date"],
        payment_frequency_months=dates["payment_frequency_months"],
        payment_day=dates["payment_day"],
        determination_offset_business_days=dates["determination_offset_business_days"],
        effective_date=dates["effective_date"],
        reinvestment_period_end=dates["reinvestment_period_end"],
        non_call_period_end=dates["non_call_period_end"],
        stated_maturity=dates["stated_maturity"],
        tranches=tuple(tranches),
        oc_tests=tuple(oc_tests),
        ic_tests=tuple(ic_tests),
        eod_par_test=eod,
        fees=fees,
        collateral_terms=collateral_terms,
        interest_rules=interest_rules,
        principal_rules=principal_rules,
        enforcement_rules=enforcement_rules,
        note_payment_sequence=nps,
        concentration_limits=concentration,
        quality_tests=quality,
        wal_test_schedule=wal_schedule,
        unresolved_provisions=unresolved,
        model_type=config.model_type,
        version=config.version,
        sources=sources,
    )


__all__ = [
    "CoverageConfig",
    "CoverageTestConfig",
    "DealConfig",
    "EoDParConfig",
    "RuleConfig",
    "ScenarioConfig",
    "Sourced",
    "TrancheConfig",
    "UnresolvedConfig",
    "WaterfallConfig",
    "build_domain_terms",
    "load_deal_config",
    "load_scenario_config",
]
