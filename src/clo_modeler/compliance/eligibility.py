"""Eligibility criteria for collateral obligations.

The MFIC "Eligibility Criteria" (Indenture §12.2 and the "Collateral
Obligation" definition) contain many legal and documentary conditions that
cannot be evaluated from a loan tape (e.g. assignability, tax status). The
model checks the subset that is observable from loan-level data; each
criterion is configurable and reported individually.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from clo_modeler.collateral.loan import DEFAULT_RATINGS, Loan
from clo_modeler.core.results import CheckOutcome


@dataclass(frozen=True, slots=True)
class EligibilityCriteria:
    """Observable eligibility criteria (all optional).

    Attributes:
        max_maturity: Latest permitted maturity (e.g. the notes' Stated Maturity).
        allowed_liens: Permitted lien types.
        allowed_countries: Permitted domiciles (``None`` = any).
        require_usd: Collateral must be USD denominated (always true in the model).
        exclude_defaulted: Defaulted obligations are ineligible.
        exclude_default_ratings: Ratings of CC / SD / D are ineligible.
        min_purchase_price: Minimum purchase price as a fraction of par.
        source: Contractual citation attached to each outcome.
    """

    max_maturity: date | None = None
    allowed_liens: frozenset[str] | None = None
    allowed_countries: frozenset[str] | None = None
    require_usd: bool = True
    exclude_defaulted: bool = True
    exclude_default_ratings: bool = True
    min_purchase_price: float | None = None
    source: str | None = None


class EligibilityTests:
    """Checks a single obligation against observable Eligibility Criteria.

    State ownership: none.
    """

    def __init__(self, criteria: EligibilityCriteria | None = None) -> None:
        self.criteria = criteria or EligibilityCriteria()

    def evaluate(self, loan: Loan, as_of: date) -> list[CheckOutcome]:
        """Evaluate each configured eligibility criterion for ``loan``.

        Output: one ``CheckOutcome`` per criterion. State mutation: none.
        """
        c = self.criteria
        out: list[CheckOutcome] = []

        def add(name: str, passed: bool, detail: str) -> None:
            out.append(
                CheckOutcome(
                    name=name,
                    value=None,
                    threshold=None,
                    passed=passed,
                    detail=detail,
                    source=c.source,
                    category="eligibility",
                )
            )

        add(
            "not_matured",
            loan.terms.maturity_date > as_of,
            f"maturity {loan.terms.maturity_date} after {as_of}",
        )
        if c.max_maturity is not None:
            add(
                "maturity_before_limit",
                loan.terms.maturity_date <= c.max_maturity,
                f"maturity {loan.terms.maturity_date} <= {c.max_maturity}",
            )
        if c.exclude_defaulted:
            add(
                "not_defaulted",
                not loan.state.is_defaulted and loan.state.defaulted_par == 0.0,
                "obligation is not a Defaulted Obligation",
            )
        if c.exclude_default_ratings:
            add(
                "rating_above_cc",
                loan.rating_sp not in DEFAULT_RATINGS,
                f"S&P-style rating {loan.rating_sp} above CC",
            )
        if c.allowed_liens is not None:
            add(
                "permitted_lien",
                (loan.terms.lien or "first_lien") in c.allowed_liens,
                f"lien {loan.terms.lien} in {sorted(c.allowed_liens)}",
            )
        if c.allowed_countries is not None:
            add(
                "permitted_domicile",
                (loan.terms.country or "US") in c.allowed_countries,
                f"domicile {loan.terms.country}",
            )
        if c.min_purchase_price is not None:
            add(
                "minimum_price",
                loan.terms.purchase_price >= c.min_purchase_price,
                f"price {loan.terms.purchase_price:.4f} >= {c.min_purchase_price:.4f}",
            )
        return out

    def is_eligible(self, loan: Loan, as_of: date) -> bool:
        """``True`` only if every configured criterion passes."""
        return all(check.passed for check in self.evaluate(loan, as_of))


__all__ = ["EligibilityCriteria", "EligibilityTests"]
