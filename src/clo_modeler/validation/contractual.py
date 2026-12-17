"""Checks that configuration and model behaviour match the documented contract."""

from __future__ import annotations

from collections.abc import Sequence

from clo_modeler.core.results import CheckOutcome, SimulationResult
from clo_modeler.core.terms import DealTerms
from clo_modeler.data.config import DealConfig
from clo_modeler.waterfall.rules import PaymentCategory, PaymentRule


def _check(name: str, passed: bool, detail: str, source: str | None = None) -> CheckOutcome:
    return CheckOutcome(name, None, None, passed, detail, source=source, category="contractual")


class ContractualValidator:
    """Verifies traceability and consistency of contractual inputs and behaviour.

    Configuration checks: every populated value cites a source (and a section
    when verified); capital structure consistent with the authorised amount;
    waterfall clauses complete, ordered and sourced; coverage thresholds ordered.
    Behavioural checks on a simulation: senior-before-junior payment priority,
    deferral only on deferrable classes, no reinvestment after the Reinvestment
    Period, cures only when a test failed.
    """

    def check_source_coverage(self, config: DealConfig) -> list[CheckOutcome]:
        """Every non-null contractual value cites a source id (and a section if verified)."""
        out = []
        missing = [
            p for p, item in config.iter_sourced() if item.value is not None and not item.source
        ]
        out.append(
            _check(
                "values_cite_a_source",
                not missing,
                f"{len(missing)} populated values without a source id: {missing[:5]}",
            )
        )
        if config.model_type == "transaction_specific":
            unverified = [
                p
                for p, item in config.iter_sourced()
                if item.value is not None and item.status != "verified"
            ]
            out.append(
                _check(
                    "transaction_values_verified",
                    not unverified,
                    f"{len(unverified)} populated values not verified: {unverified[:5]}",
                )
            )
            rules = [
                *config.waterfalls.interest,
                *config.waterfalls.principal,
                *config.waterfalls.enforcement,
            ]
            bad = [r.step_id for r in rules if r.status != "verified" or not r.section]
            out.append(
                _check(
                    "waterfall_clauses_verified",
                    not bad,
                    f"{len(bad)} clauses without a verified section: {bad[:5]}",
                )
            )
        return out

    def check_capital_structure(
        self, terms: DealTerms, authorised_amount: float | None = None
    ) -> list[CheckOutcome]:
        """Tranche ordering, uniqueness, deferrability and totals."""
        out = []
        ranks = [t.priority_rank for t in terms.tranches]
        out.append(_check("seniority_order", ranks == sorted(ranks), f"priority ranks {ranks}"))
        total = sum(t.original_balance or 0.0 for t in terms.tranches)
        if authorised_amount is not None:
            out.append(
                _check(
                    "authorised_amount",
                    abs(total - authorised_amount) < 0.5,
                    f"sum of classes {total:,.0f} vs authorised {authorised_amount:,.0f}",
                    "Indenture §2.3",
                )
            )
        sub_last = all(not t.is_subordinated for t in terms.tranches[: len(terms.secured_tranches)])
        out.append(_check("subordinated_most_junior", sub_last, "subordinated notes rank last"))
        senior = terms.secured_tranches[0] if terms.secured_tranches else None
        out.append(
            _check(
                "senior_class_not_deferrable",
                senior is not None and senior.is_deferrable is False,
                f"senior class {senior.tranche_id if senior else None} deferrable="
                f"{senior.is_deferrable if senior else None}",
            )
        )
        for test_kind, tests in (("OC", terms.oc_tests), ("IC", terms.ic_tests)):
            thresholds = [t.threshold for t in tests if t.threshold is not None]
            out.append(
                _check(
                    f"{test_kind}_thresholds_decrease_with_seniority",
                    thresholds == sorted(thresholds, reverse=True),
                    f"{test_kind} thresholds {thresholds}",
                )
            )
            for t in tests:
                expected = [
                    x.tranche_id
                    for x in terms.tranches
                    if not x.is_subordinated
                    and x.priority_rank <= terms.tranche(t.tranche_id).priority_rank
                ]
                out.append(
                    _check(
                        f"{t.name}_denominator",
                        list(t.classes) == expected,
                        f"classes {list(t.classes)} vs senior-through {expected}",
                    )
                )
        return out

    def check_waterfall_definition(
        self, rules: Sequence[PaymentRule], terms: DealTerms | None = None, name: str = "interest"
    ) -> list[CheckOutcome]:
        """Waterfall clauses are complete, ordered and each cites a section."""
        out = []
        ids = [r.step_id for r in rules]
        out.append(_check(f"{name}_unique_steps", len(ids) == len(set(ids)), f"{len(ids)} steps"))
        out.append(
            _check(
                f"{name}_ends_with_residual",
                bool(rules) and rules[-1].category is PaymentCategory.RESIDUAL,
                f"last step {ids[-1] if ids else None}",
            )
        )
        unsourced = [r.step_id for r in rules if not r.source_section]
        out.append(_check(f"{name}_steps_sourced", not unsourced, f"unsourced: {unsourced}"))
        if terms is not None:
            interest_order = [
                terms.tranche(r.payee).priority_rank
                for r in rules
                if r.category is PaymentCategory.NOTE_INTEREST and r.payee
            ]
            out.append(
                _check(
                    f"{name}_interest_senior_first",
                    interest_order == sorted(interest_order),
                    f"note-interest steps by rank {interest_order}",
                )
            )
        return out

    def check_simulation_behaviour(
        self, result: SimulationResult, terms: DealTerms
    ) -> list[CheckOutcome]:
        """Behavioural contract checks on a completed simulation."""
        out = []
        deferrable = {t.tranche_id for t in terms.tranches if t.is_deferrable}
        bad_deferral = sorted(
            {
                tid
                for p in result.periods
                for tid, v in p.tranche_interest_deferred.items()
                if v > 0 and tid not in deferrable
            }
        )
        out.append(
            _check(
                "deferral_only_on_deferrable_classes",
                not bad_deferral,
                f"non-deferrable classes deferred: {bad_deferral}",
                "Indenture §2.7(a)",
            )
        )
        reinvest_after = [
            p.period
            for p in result.periods
            if p.collateral_purchases > 0 and p.lifecycle != "reinvestment"
        ]
        out.append(
            _check(
                "no_reinvestment_outside_reinvestment_period",
                not reinvest_after,
                f"periods: {reinvest_after}",
                "Indenture §11.1(a)(ii)(L),(M)",
            )
        )
        cure_without_failure = [
            p.period
            for p in result.periods
            if any(
                s.get("category") == "coverage_test_cure" and s.get("paid", 0) > 0
                for s in p.waterfall_trace
            )
            and not p.coverage_failures()
        ]
        out.append(
            _check(
                "cures_only_after_test_failure",
                not cure_without_failure,
                f"periods: {cure_without_failure}",
                "Indenture §11.1(a)(i)(F),(H),(K)",
            )
        )
        senior_ids = [t.tranche_id for t in terms.secured_tranches]
        violations = []
        for p in result.periods:
            if p.lifecycle in {"enforcement", "stated_maturity"}:
                continue
            for i, junior in enumerate(senior_ids):
                if p.tranche_principal_paid.get(junior, 0.0) <= 0:
                    continue
                for senior in senior_ids[:i]:
                    if p.tranche_balances.get(senior, 0.0) > 1.0:
                        violations.append((p.period, junior, senior))
        out.append(
            _check(
                "sequential_principal_priority",
                not violations,
                f"junior principal paid while senior outstanding: {violations[:3]}",
                "Indenture §1.1 'Note Payment Sequence'",
            )
        )
        residual_while_failing = [
            p.period
            for p in result.periods
            if p.subordinated_distributions > 0
            and p.coverage_failures()
            and p.lifecycle not in {"enforcement", "stated_maturity", "optional_redemption"}
            and any(
                s.get("category") == "coverage_test_cure" and s.get("unpaid", 0) > 0.01
                for s in p.waterfall_trace
            )
        ]
        out.append(
            _check(
                "no_residual_while_cure_unpaid",
                not residual_while_failing,
                f"periods: {residual_while_failing}",
            )
        )
        return out


__all__ = ["ContractualValidator"]
