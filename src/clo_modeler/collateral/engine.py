"""Collateral-side projection for one Collection Period."""

from __future__ import annotations

from datetime import date

import numpy as np

from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.core.conventions import Money, Rate, annual_to_periodic_rate
from clo_modeler.core.scenario import ScenarioAssumptions

MIGRATION_SEED_SALT = 7_919
"""Salt mixed into the seed so rating-migration draws are independent of default draws."""


class CollateralCashflowEngine:
    """Projects collateral cash flows and classifies them into proceeds.

    Separates *how much cash the assets generate* (Loan / CollateralPool) from
    *how the indenture classifies that cash* (Interest vs Principal Proceeds).

    State ownership: none — operates on a pool passed in.
    """

    def apply_rating_migration(
        self, pool: CollateralPool, scenario: ScenarioAssumptions, period: int, period_years: float
    ) -> list[str]:
        """Downgrade performing non-CCC loans to CCC with the scenario migration rate.

        The annual ``ccc_migration_rate`` is converted to a periodic probability
        and loans are selected with a generator seeded by
        ``(scenario.seed, period, salt)`` — reproducible in both default modes.
        Only the S&P-style and Fitch-style current ratings change; cash flows
        are unaffected (migration matters through the CCC Excess adjustment
        and concentration tests). Returns downgraded loan ids.
        """
        if scenario.ccc_migration_rate <= 0.0:
            return []
        p = annual_to_periodic_rate(scenario.ccc_migration_rate, period_years)
        rng = np.random.default_rng([scenario.seed, period, MIGRATION_SEED_SALT])
        downgraded = []
        for loan in pool:
            draw = rng.random()
            if loan.state.current_par > 0 and not loan.is_ccc() and draw < p:
                loan.state.current_rating_sp = "CCC"
                loan.state.current_rating_fitch = "CCC"
                downgraded.append(loan.loan_id)
        return downgraded

    def mark_to_market(self, pool: CollateralPool, scenario: ScenarioAssumptions) -> None:
        """Set each loan's market price from the scenario pricing assumptions.

        Performing non-CCC loans: ``performing_price``; CCC loans: ``ccc_price``.
        (Defaulted par is valued at ``defaulted_price`` by the adjustments.)
        """
        for loan in pool:
            loan.state.market_price = (
                scenario.ccc_price if loan.is_ccc() else scenario.performing_price
            )

    def project_period(
        self,
        pool: CollateralPool,
        start: date,
        end: date,
        scenario: ScenarioAssumptions,
        period: int,
        *,
        reference_rate: Rate | None = None,
    ) -> dict[str, Money]:
        """Project pool cash flows for the Collection Period ``[start, end)``.

        Sequence: rating migration -> mark to market -> loan-level projection
        (defaults, recoveries, interest, scheduled principal, prepayments).
        Output: raw cash-flow categories plus ``downgrades`` count.
        State mutation: yes (pool loans).
        """
        period_years = (end - start).days / 365.0
        downgraded = self.apply_rating_migration(pool, scenario, period, period_years)
        raw = pool.aggregate_cashflows(start, end, scenario, period, reference_rate=reference_rate)
        self.mark_to_market(pool, scenario)
        raw["downgrades"] = float(len(downgraded))
        return raw

    def classify_proceeds(self, raw: dict[str, Money]) -> tuple[dict[str, Money], dict[str, Money]]:
        """Split raw collections into Interest Proceeds and Principal Proceeds.

        Following Indenture §1.1 (MFIC): interest payments received on the
        Collateral Obligations are Interest Proceeds; every other amount —
        scheduled and unscheduled principal, and all collections on Defaulted
        Obligations (until they exceed the defaulted principal balance, which
        a recovery below par never does) — is Principal Proceeds. Sale proceeds
        of liquidated collateral (``sale_proceeds``) are Principal Proceeds.

        Output: ``(interest_proceeds, principal_proceeds)`` maps.
        State mutation: none.
        """
        interest = {"collateral_interest": raw.get("interest", 0.0)}
        principal = {
            "scheduled_principal": raw.get("scheduled_principal", 0.0),
            "prepayments": raw.get("prepayment", 0.0),
            "recoveries": raw.get("recovery", 0.0),
        }
        if raw.get("sale_proceeds"):
            principal["sale_proceeds"] = raw["sale_proceeds"]
        return interest, principal


__all__ = ["CollateralCashflowEngine"]
