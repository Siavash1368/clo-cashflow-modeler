"""Checks that configuration and model behaviour match the documented contract."""

from __future__ import annotations

from clo_modeler.core.results import CheckOutcome
from clo_modeler.core.terms import DealTerms
from clo_modeler.data.config import DealConfig
from clo_modeler.exceptions import not_implemented
from clo_modeler.waterfall.rules import PaymentRule


class ContractualValidator:
    """Verifies traceability and consistency of contractual inputs.

    Examples of checks (Phase 8): every populated term has a section reference;
    tranche balances sum to the stated total; waterfall steps are complete and in
    indenture order; thresholds are internally consistent.
    """

    def check_source_coverage(self, config: DealConfig) -> list[CheckOutcome]:
        """Every non-null contractual value cites a source id and section. Phase 8."""
        raise not_implemented("ContractualValidator.check_source_coverage", phase=8)

    def check_capital_structure(self, terms: DealTerms) -> list[CheckOutcome]:
        """Tranche ordering, uniqueness and totals agree with the indenture. Phase 8."""
        raise not_implemented(
            "ContractualValidator.check_capital_structure", phase=8, dependency="Capital structure"
        )

    def check_waterfall_definition(self, rules: list[PaymentRule]) -> list[CheckOutcome]:
        """Waterfall clauses are complete, ordered and each cites a section. Phase 8."""
        raise not_implemented(
            "ContractualValidator.check_waterfall_definition",
            phase=8,
            dependency="Priority of Payments transcription",
        )


__all__ = ["ContractualValidator"]
