"""Immutable, deal-level contractual terms.

:class:`DealTerms` holds what the indenture fixes at closing: identity, key
dates, payment schedule, capital structure, coverage tests, fees, collateral
definitions and the three Priorities of Payments (as data). It never changes
during a simulation; anything that evolves belongs in
:class:`clo_modeler.core.state.TransactionState`.

Optional contractual fields default to ``None`` meaning TBD / not yet verified.
Contractual values should be populated from the indenture, with their sources
recorded in ``sources`` (key = field name). A populated value can still be
*unverified* (e.g. extracted but not yet checked); :meth:`DealTerms.require`
distinguishes "missing" from "present but unverified".

Amendments never mutate a ``DealTerms`` instance: :meth:`DealTerms.amend`
returns a new version that records the amendment, keeping the historical
terms available for reproduction of earlier runs.

See docs/TRANSACTION_SPECIFICATION.md.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from datetime import date
from itertools import pairwise
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from clo_modeler.core.conventions import (
    DEFAULT_CURRENCY,
    DayCountConvention,
    Money,
    Rate,
    add_months,
    next_business_day,
    subtract_business_days,
)
from clo_modeler.core.provenance import SourceReference, VerificationStatus
from clo_modeler.exceptions import UnverifiedTermError

if TYPE_CHECKING:
    from clo_modeler.coverage.ic import ICTest
    from clo_modeler.coverage.oc import OCTest
    from clo_modeler.data.config import DealConfig, Sourced
    from clo_modeler.liabilities.tranche import TrancheTerms
    from clo_modeler.waterfall.rules import PaymentRule

MODEL_TYPES = ("transaction_specific", "illustrative")


def _empty_sources() -> Mapping[str, SourceReference]:
    """Create an empty, read-only source mapping."""
    return MappingProxyType({})


def _empty_floats() -> Mapping[str, float]:
    """Create an empty, read-only numeric mapping."""
    return MappingProxyType({})


def _freeze(mapping: Mapping[str, Any] | None) -> Mapping[str, Any]:
    return MappingProxyType(dict(mapping or {}))


# ------------------------------------------------------------- component terms
@dataclass(frozen=True, slots=True)
class FeeTerms:
    """Fee and expense provisions (immutable).

    Attributes:
        admin_expense_cap_bps: Variable component of the Administrative Expense
            Cap, bps p.a. of the Fee Basis Amount (ACT/360).
        admin_expense_cap_fixed_annual: Fixed component, USD p.a. (30/360).
        senior_management_fee_bps: Senior (or single) collateral management fee,
            bps p.a. of the Fee Basis Amount (ACT/360).
        subordinated_management_fee_bps: Subordinated management fee, bps p.a.
        incentive_fee_pct: Share of residual cash paid as incentive fee once the
            hurdle is met (``None`` = no incentive fee).
        incentive_fee_hurdle_irr: Subordinated-note IRR hurdle for the incentive fee.
        sources: Field name -> :class:`SourceReference`.
    """

    admin_expense_cap_bps: float | None = None
    admin_expense_cap_fixed_annual: Money | None = None
    senior_management_fee_bps: float | None = None
    subordinated_management_fee_bps: float | None = None
    incentive_fee_pct: float | None = None
    incentive_fee_hurdle_irr: float | None = None
    sources: Mapping[str, SourceReference] = field(default_factory=_empty_sources)

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if f.name != "sources" and value is not None and value < 0:
                raise ValueError(f"FeeTerms.{f.name} must be non-negative")
        object.__setattr__(self, "sources", _freeze(self.sources))


@dataclass(frozen=True, slots=True)
class CollateralTerms:
    """Collateral definitions used by the coverage tests and reinvestment.

    Attributes:
        ccc_excess_threshold: CCC Excess threshold as a fraction of the
            Collateral Principal Amount (MFIC: 17.5%).
        discount_threshold_high_rating: Purchase price below which an obligation
            rated "B-" or higher is a Discount Obligation (MFIC: 80%).
        discount_threshold_low_rating: Same, for obligations rated below "B-"
            (MFIC: 85%).
        defaulted_zero_after_years: Defaulted Obligations held longer than this
            are carried at zero in the Adjusted Collateral Principal Amount.
        target_initial_par: Target Initial Par Amount.
        sources: Field name -> :class:`SourceReference`.
    """

    ccc_excess_threshold: float | None = None
    discount_threshold_high_rating: float | None = None
    discount_threshold_low_rating: float | None = None
    defaulted_zero_after_years: float | None = None
    target_initial_par: Money | None = None
    sources: Mapping[str, SourceReference] = field(default_factory=_empty_sources)

    def __post_init__(self) -> None:
        object.__setattr__(self, "sources", _freeze(self.sources))


@dataclass(frozen=True, slots=True)
class EventOfDefaultParTest:
    """Event of Default par-coverage test (MFIC: Indenture §5.1(g)).

    Ratio = (Collateral Principal Amount + Market Value of Defaulted Obligations)
    / Aggregate Outstanding Amount of ``tranche_id``; an Event of Default occurs
    when it is below ``threshold``.
    """

    tranche_id: str
    threshold: float
    source_section: str | None = None


@dataclass(frozen=True, slots=True)
class UnresolvedProvision:
    """A contractual provision identified in the documents but not modeled.

    Attributes:
        provision: Short name.
        section: Document reference.
        treatment: How the model handles it (e.g. "assumed not triggered").
        blocking: If ``True`` the transaction-specific engine refuses to run.
    """

    provision: str
    section: str | None = None
    treatment: str = ""
    blocking: bool = False


@dataclass(frozen=True, slots=True)
class Amendment:
    """Record of a contractual amendment producing a new terms version."""

    version: str
    effective_date: date | None
    description: str
    source: SourceReference | None = None
    changed_fields: tuple[str, ...] = ()


# -------------------------------------------------------------------- DealTerms
@dataclass(frozen=True, slots=True)
class DealTerms:
    """Contractual terms of one CLO transaction (immutable).

    Attributes:
        deal_id: Short internal identifier
            (e.g. ``"mfic_bethesda_clo_2"``).
        issuer_name: Legal name of the issuer.
            Indenture: cover page / preamble.
        closing_date: Closing date.
            Indenture: definition of "Closing Date".
        currency: Deal currency (ISO 4217).
        first_payment_date: First contractual Payment Date (unadjusted).
        payment_frequency_months: Months between Payment Dates.
        payment_day: Day of month of each (unadjusted) Payment Date.
        determination_offset_business_days: Business days between the end of a
            Collection Period (Determination Date) and the Payment Date.
        effective_date: Effective Date (end of ramp-up), if defined.
        reinvestment_period_end: Last day of the Reinvestment Period.
        non_call_period_end: First date after the Non-Call Period.
        stated_maturity: Stated Maturity of the secured notes.
        tranches: Tranche terms in order of seniority
            (most senior first).
        oc_tests / ic_tests: Coverage tests (each names its denominator classes).
        eod_par_test: Event of Default par-coverage test, if any.
        fees: Fee and expense terms.
        collateral_terms: Collateral definitions used by adjustments.
        interest_rules / principal_rules / enforcement_rules: Priorities of
            Payments as ordered :class:`PaymentRule` data.
        note_payment_sequence: Ordered ``(action, tranche_id)`` pairs where
            ``action`` is ``"principal"``, ``"interest"`` or ``"deferred"``.
        concentration_limits: Limitation name -> threshold (fraction).
        quality_tests: Collateral Quality Test name -> threshold.
        wal_test_schedule: ``(payment_date, max WAL years)`` pairs.
        unresolved_provisions: Provisions identified but not modeled.
        model_type: ``"transaction_specific"`` or ``"illustrative"``.
        version: Terms version label; amendments create new versions.
        amendments: Amendment history (oldest first).
        sources: Mapping from field name to :class:`SourceReference`.

    State ownership: none — immutable reference data.
    """

    # -------------------------------------------------- Transaction identity

    deal_id: str
    issuer_name: str

    # ---------------------------------------------------- Contractual terms

    closing_date: date | None = None
    currency: str = DEFAULT_CURRENCY
    first_payment_date: date | None = None
    payment_frequency_months: int | None = None
    payment_day: int | None = None
    determination_offset_business_days: int | None = None
    effective_date: date | None = None
    reinvestment_period_end: date | None = None
    non_call_period_end: date | None = None
    stated_maturity: date | None = None

    # ----------------------------------------------------- Capital structure

    tranches: tuple[TrancheTerms, ...] = ()

    # ------------------------------------------------ Tests, fees, waterfalls

    oc_tests: tuple[OCTest, ...] = ()
    ic_tests: tuple[ICTest, ...] = ()
    eod_par_test: EventOfDefaultParTest | None = None
    fees: FeeTerms | None = None
    collateral_terms: CollateralTerms | None = None
    interest_rules: tuple[PaymentRule, ...] = ()
    principal_rules: tuple[PaymentRule, ...] = ()
    enforcement_rules: tuple[PaymentRule, ...] = ()
    note_payment_sequence: tuple[tuple[str, str], ...] = ()
    concentration_limits: Mapping[str, float] = field(default_factory=_empty_floats)
    quality_tests: Mapping[str, float] = field(default_factory=_empty_floats)
    wal_test_schedule: tuple[tuple[date, float], ...] = ()
    unresolved_provisions: tuple[UnresolvedProvision, ...] = ()

    # ------------------------------------------------- Model identity/version

    model_type: str = "illustrative"
    version: str = "1"
    amendments: tuple[Amendment, ...] = ()

    # ----------------------------------------------------- Source provenance

    sources: Mapping[str, SourceReference] = field(default_factory=_empty_sources)

    # ------------------------------------------------ Structural validation

    def __post_init__(self) -> None:
        """Structural checks only (no financial judgement).

        Validates transaction identifiers, payment frequency,
        chronological ordering, tranche uniqueness and source mappings,
        and freezes every nested collection.

        State mutation: initialization only.
        """

        if not self.deal_id.strip():
            raise ValueError("deal_id must be non-empty")

        if not self.issuer_name.strip():
            raise ValueError("issuer_name must be non-empty")

        if self.payment_frequency_months is not None and self.payment_frequency_months <= 0:
            raise ValueError("payment_frequency_months must be positive when set")

        if self.payment_day is not None and not 1 <= self.payment_day <= 31:
            raise ValueError("payment_day must be a day of month")

        if self.model_type not in MODEL_TYPES:
            raise ValueError(f"model_type must be one of {MODEL_TYPES}")

        # Validate chronological ordering of known contractual dates.

        ordered = [
            ("closing_date", self.closing_date),
            ("first_payment_date", self.first_payment_date),
            ("stated_maturity", self.stated_maturity),
        ]

        known = [(name, value) for name, value in ordered if value is not None]

        for (n1, d1), (n2, d2) in pairwise(known):
            if d1 >= d2:
                raise ValueError(f"{n1} ({d1}) must precede {n2} ({d2})")

        # Convert every collection to an immutable container.

        for name in (
            "tranches",
            "oc_tests",
            "ic_tests",
            "interest_rules",
            "principal_rules",
            "enforcement_rules",
            "unresolved_provisions",
            "amendments",
        ):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        object.__setattr__(
            self,
            "note_payment_sequence",
            tuple((str(a), str(t)) for a, t in self.note_payment_sequence),
        )
        object.__setattr__(
            self,
            "wal_test_schedule",
            tuple((d, float(v)) for d, v in self.wal_test_schedule),
        )
        object.__setattr__(self, "concentration_limits", _freeze(self.concentration_limits))
        object.__setattr__(self, "quality_tests", _freeze(self.quality_tests))

        # Validate unique tranche identifiers.

        names = [t.tranche_id for t in self.tranches]

        if len(names) != len(set(names)):
            raise ValueError("tranche_id values must be unique")

        known_ids = set(names)
        coverage_tests: tuple[OCTest | ICTest, ...] = (*self.oc_tests, *self.ic_tests)
        for test in coverage_tests:
            missing = set(test.classes) - known_ids if known_ids else set()
            if missing:
                raise ValueError(f"coverage test {test.name!r} references unknown {missing}")
        for action, tranche_id in self.note_payment_sequence:
            if action not in {"principal", "interest", "deferred"}:
                raise ValueError(f"invalid note payment sequence action {action!r}")
            if known_ids and tranche_id not in known_ids:
                raise ValueError(f"note payment sequence references unknown {tranche_id!r}")

        # Validate source mapping keys.

        valid_fields = {f.name for f in fields(self)}

        unknown = set(self.sources) - valid_fields

        if unknown:
            raise ValueError(f"sources reference unknown fields: {sorted(unknown)}")

        # Freeze the source mapping to prevent subsequent modification.

        object.__setattr__(
            self,
            "sources",
            MappingProxyType(dict(self.sources)),
        )

    # -------------------------------------------------------------- Helpers

    def unverified_fields(self) -> list[str]:
        """List term fields that are still ``None`` (TBD).

        Purpose:
            Development checklist for contractual data completion.

        Inputs:
            None.

        Returns:
            Names of contractual fields whose values remain missing.

        Note:
            This checks missing values, not independent source verification;
            see :meth:`populated_but_unverified` for the latter.

        State mutation:
            None.
        """

        skip = {"sources", "tranches"}

        return [
            f.name for f in fields(self) if f.name not in skip and getattr(self, f.name) is None
        ]

    def missing_fields(self) -> list[str]:
        """Alias of :meth:`unverified_fields` with an unambiguous name."""
        return self.unverified_fields()

    def populated_but_unverified(self) -> list[str]:
        """Fields that hold a value whose source is not VERIFIED.

        A value without any source entry is reported as well.
        """
        skip = {
            "sources",
            "currency",
            "model_type",
            "version",
            "amendments",
            "deal_id",
            "unresolved_provisions",
        }
        out = []
        for f in fields(self):
            value = getattr(self, f.name)
            if f.name in skip or value is None or value == () or value == {}:
                continue
            if isinstance(value, Mapping) and not value:
                continue
            ref = self.sources.get(f.name)
            if ref is None or not ref.is_verified:
                out.append(f.name)
        return out

    def require(self, field_name: str, *, verified: bool = False) -> Any:
        """Return a term, raising UnverifiedTermError if still TBD.

        Financial code should use this method rather than reading
        optional contractual fields directly.

        Inputs:
            field_name: Name of the required contractual field.
            verified: If ``True`` the value must also carry a VERIFIED source.

        Returns:
            The populated contractual value.

        Raises:
            AttributeError: If the requested field does not exist.
            UnverifiedTermError: If the requested value is None (or not
                verified when ``verified=True``).

        State mutation:
            None.
        """

        valid_fields = {f.name for f in fields(self)}

        if field_name not in valid_fields:
            raise AttributeError(f"DealTerms has no contractual field '{field_name}'")

        value = getattr(self, field_name)

        if value is None:
            raise UnverifiedTermError(
                f"DealTerms.{field_name} is TBD; "
                "verify it in the indenture "
                "(docs/TRANSACTION_SPECIFICATION.md) before using it."
            )

        if verified:
            ref = self.sources.get(field_name)
            if ref is None or not ref.is_verified:
                raise UnverifiedTermError(
                    f"DealTerms.{field_name} = {value!r} is populated but not verified "
                    "against a primary-document section."
                )

        return value

    # --------------------------------------------------------- Capital view

    def tranche(self, tranche_id: str) -> TrancheTerms:
        """Return the terms of ``tranche_id`` (raises ``KeyError``)."""
        for t in self.tranches:
            if t.tranche_id == tranche_id:
                return t
        raise KeyError(tranche_id)

    @property
    def secured_tranches(self) -> tuple[TrancheTerms, ...]:
        """Interest-bearing (non-subordinated) classes in seniority order."""
        return tuple(t for t in self.tranches if not t.is_subordinated)

    @property
    def subordinated_tranches(self) -> tuple[TrancheTerms, ...]:
        """Residual / subordinated classes."""
        return tuple(t for t in self.tranches if t.is_subordinated)

    # ------------------------------------------------------ Payment schedule

    def payment_dates(self, through: date | None = None) -> list[date]:
        """Business-day-adjusted Payment Dates from the first through Stated Maturity.

        Unadjusted dates fall every ``payment_frequency_months`` on
        ``payment_day``; each is rolled to the following business day
        (weekend-only calendar, A-011). The final date is the Stated Maturity.
        """
        first = self.require("first_payment_date")
        freq = self.require("payment_frequency_months")
        maturity = self.require("stated_maturity")
        day = self.payment_day if self.payment_day is not None else first.day
        end = min(through, maturity) if through is not None else maturity
        out: list[date] = []
        k = 0
        while True:
            unadjusted = add_months(first, k * freq, day=day)
            if unadjusted > end:
                break
            out.append(next_business_day(unadjusted))
            k += 1
        if through is None and (not out or out[-1] < next_business_day(maturity)):
            out.append(next_business_day(maturity))
        return out

    def determination_date(self, payment_date: date) -> date:
        """Determination Date (end of the Collection Period) for ``payment_date``.

        Falls ``determination_offset_business_days`` business days before the
        Payment Date (MFIC: tenth Business Day prior, "Collection Period").
        """
        offset = self.determination_offset_business_days
        if offset is None:
            return payment_date
        return subtract_business_days(payment_date, offset)

    def wal_test_limit(self, as_of: date) -> float | None:
        """Maximum WAL from the WAL test schedule applying on ``as_of``.

        Uses the value for the most recent schedule date on or before ``as_of``.
        """
        limit = None
        for d, value in self.wal_test_schedule:
            if d <= as_of:
                limit = value
        return limit

    # ----------------------------------------------------- Executability

    def execution_issues(self) -> list[str]:
        """Reasons the terms cannot drive a simulation (empty list = executable).

        Illustrative configurations need structural completeness only.
        Transaction-specific configurations additionally require every
        waterfall clause and coverage test to cite a verified section and no
        blocking unresolved provision.
        """
        issues: list[str] = []
        required = (
            "closing_date",
            "first_payment_date",
            "payment_frequency_months",
            "reinvestment_period_end",
            "stated_maturity",
        )
        for name in required:
            if getattr(self, name) is None:
                issues.append(f"missing term: {name}")
        if not self.tranches:
            issues.append("missing capital structure")
        for t in self.tranches:
            if t.original_balance is None:
                issues.append(f"tranche {t.tranche_id}: missing original_balance")
            if not t.is_subordinated and t.spread_bps is None and t.fixed_coupon is None:
                issues.append(f"tranche {t.tranche_id}: missing coupon")
            if not t.is_subordinated and t.is_deferrable is None:
                issues.append(f"tranche {t.tranche_id}: deferrability not verified")
        if not self.interest_rules or not self.principal_rules:
            issues.append("missing Priority of Payments rules")
        if self.fees is None:
            issues.append("missing fee terms")
        if self.collateral_terms is None:
            issues.append("missing collateral terms")
        if self.model_type == "transaction_specific":
            for rule in (*self.interest_rules, *self.principal_rules, *self.enforcement_rules):
                if not rule.source_section:
                    issues.append(f"rule {rule.step_id} lacks a source section")
            all_tests: tuple[OCTest | ICTest, ...] = (*self.oc_tests, *self.ic_tests)
            for test in all_tests:
                if test.threshold is None or not test.source_section:
                    issues.append(f"coverage test {test.name} not verified")
            for provision in self.unresolved_provisions:
                if provision.blocking:
                    issues.append(f"blocking unresolved provision: {provision.provision}")
        return issues

    def assert_executable(self) -> None:
        """Raise :class:`UnverifiedTermError` listing every execution issue."""
        issues = self.execution_issues()
        if issues:
            raise UnverifiedTermError(
                f"DealTerms '{self.deal_id}' v{self.version} is not executable:\n- "
                + "\n- ".join(issues)
            )

    # --------------------------------------------------------- Amendments

    def amend(
        self,
        *,
        version: str,
        description: str,
        effective_date: date | None = None,
        source: SourceReference | None = None,
        **changes: Any,
    ) -> DealTerms:
        """Return a new terms version with ``changes`` applied.

        The original instance is untouched (historical terms are preserved);
        the amendment is appended to ``amendments`` with the changed field
        names. Sources for changed fields are replaced by ``source`` if given.
        """
        if version == self.version:
            raise ValueError("an amendment must carry a new version label")
        unknown = set(changes) - {f.name for f in fields(self)}
        if unknown:
            raise AttributeError(f"unknown DealTerms fields: {sorted(unknown)}")
        sources = dict(self.sources)
        if source is not None:
            for name in changes:
                sources[name] = source
        record = Amendment(
            version=version,
            effective_date=effective_date,
            description=description,
            source=source,
            changed_fields=tuple(sorted(changes)),
        )
        return dataclasses.replace(
            self,
            version=version,
            amendments=(*self.amendments, record),
            sources=sources,
            **changes,
        )

    # ----------------------------------------------- Alternative constructor

    @classmethod
    def from_config(cls, config: DealConfig) -> DealTerms:
        """Build immutable terms from a validated deal configuration.

        Purpose:
            Explicitly convert the Pydantic configuration (whose values are
            wrapped in ``Sourced`` provenance records) into domain objects:
            dates, tranche terms, coverage tests, fee terms, payment rules
            and a ``SourceReference`` per populated field. Pydantic wrappers
            are never passed through as domain values.

        Inputs:
            config: Validated DealConfig instance.

        Returns:
            DealTerms: Initialized contractual terms.

        Contractual dependency:
            Values are taken as recorded in the configuration; ``null``
            remains ``None`` (TBD) and its verification status is preserved
            in ``sources``.

        State mutation:
            None.
        """
        from clo_modeler.data.config import build_domain_terms  # avoid import cycle

        return build_domain_terms(cls, config)


def sourced_value(item: Sourced | None) -> Any:
    """Unwrap a ``Sourced`` configuration record to its raw value (or ``None``)."""
    return None if item is None else item.value


def is_verified(item: Sourced | None) -> bool:
    """Whether a ``Sourced`` configuration record is VERIFIED."""
    return item is not None and item.status == VerificationStatus.VERIFIED.value


__all__ = [
    "MODEL_TYPES",
    "Amendment",
    "CollateralTerms",
    "DayCountConvention",
    "DealTerms",
    "EventOfDefaultParTest",
    "FeeTerms",
    "Rate",
    "UnresolvedProvision",
    "is_verified",
    "sourced_value",
]
