"""Reinvestment of Principal Proceeds during the Reinvestment Period.

MFIC (Indenture §1.1 "Reinvestment Period"): from the Closing Date to and
including the earliest of (i) the Payment Date in April 2029, (ii) acceleration
under §5.2, (iii) the manager's election that it can no longer reinvest and
(iv) certain redemptions in whole. Once ended under (i) or (iii) it cannot be
reinstated. During the period, Principal Proceeds may be applied to purchase
additional Collateral Obligations (principal clause (L)); after it they are
applied in the Note Payment Sequence (clause (M)).

Purchased assets are generated from the scenario's reinvestment assumptions
(price, spread, floor, term, rating) — they are *synthetic* by construction —
and must pass the observable eligibility criteria and the Concentration
Limitations on a pro-forma, maintain-or-improve basis (Investment Criteria
summary, §12.2; the full criteria are not reproduced, A-018).
"""

from __future__ import annotations

from datetime import date

from clo_modeler.collateral.loan import Loan, LoanState, LoanTerms
from clo_modeler.compliance.concentration import ConcentrationTests
from clo_modeler.compliance.eligibility import EligibilityTests
from clo_modeler.core.conventions import DayCountConvention, Money, RateType, add_months
from clo_modeler.core.provenance import VerificationStatus
from clo_modeler.core.results import CheckOutcome
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.core.state import TransactionState
from clo_modeler.core.terms import DealTerms
from clo_modeler.exceptions import MissingAssumptionError

REINVESTMENT_INDUSTRIES = (
    "Health Care Providers & Services",
    "Software",
    "Commercial Services & Supplies",
    "Diversified Consumer Services",
    "Insurance",
    "IT Services",
    "Professional Services",
    "Trading Companies & Distributors",
    "Chemicals",
    "Containers & Packaging",
)


class ReinvestmentManager:
    """Decides whether and how principal proceeds are reinvested.

    Attributes:
        terms: Deal terms (Reinvestment Period end, Stated Maturity).
        eligibility: Observable eligibility criteria (optional).
        concentration: Concentration Limitations (optional).
        lot_fraction: Maximum size of one purchased lot as a fraction of the
            Target Initial Par Amount (keeps purchases diversified by obligor).

    State ownership: none — mutates the state passed to ``reinvest``.
    """

    def __init__(
        self,
        terms: DealTerms,
        eligibility: EligibilityTests | None = None,
        concentration: ConcentrationTests | None = None,
        lot_fraction: float = 0.01,
    ) -> None:
        self.terms = terms
        self.eligibility = eligibility
        self.concentration = concentration
        self.lot_fraction = lot_fraction

    def reinvestment_end(self, scenario: ScenarioAssumptions | None = None) -> date:
        """Effective last day of the Reinvestment Period (incl. scenario override)."""
        end: date = self.terms.require("reinvestment_period_end")
        if scenario is not None and scenario.reinvestment_period_end_override is not None:
            end = min(end, scenario.reinvestment_period_end_override)
        return end

    def is_reinvestment_period(
        self, as_of: date, state: TransactionState, scenario: ScenarioAssumptions | None = None
    ) -> bool:
        """Whether reinvestment is permitted on ``as_of``.

        False after the end date (inclusive end), after acceleration, after a
        sticky termination, or once the transaction is terminated.
        State mutation: none.
        """
        if state.accelerated or state.reinvestment_terminated or state.terminated:
            return False
        return as_of <= self.reinvestment_end(scenario)

    def purchase_checks(
        self, candidate: Loan, state: TransactionState, as_of: date, principal_cash: Money
    ) -> list[CheckOutcome]:
        """Eligibility and pro-forma concentration outcomes for a candidate."""
        checks: list[CheckOutcome] = []
        if self.eligibility is not None:
            checks.extend(self.eligibility.evaluate(candidate, as_of))
        if self.concentration is not None:
            checks.extend(
                self.concentration.evaluate_with_purchase(state.pool, candidate, principal_cash)
            )
        return checks

    def evaluate_purchase(
        self,
        candidate: Loan,
        state: TransactionState,
        as_of: date | None = None,
        principal_cash: Money = 0.0,
    ) -> bool:
        """Whether a candidate purchase satisfies the modeled Investment Criteria.

        Output: bool. State mutation: none.
        """
        as_of = as_of or state.as_of_date
        return all(
            c.passed is not False
            for c in self.purchase_checks(candidate, state, as_of, principal_cash)
        )

    def build_candidate(
        self, par: Money, scenario: ScenarioAssumptions, as_of: date, period: int, lot: int
    ) -> Loan:
        """Create a synthetic reinvestment loan from the scenario assumptions."""
        missing = [
            name
            for name in ("reinvestment_price", "reinvestment_spread_bps", "reinvestment_term_years")
            if getattr(scenario, name) is None
        ]
        if missing:
            raise MissingAssumptionError(
                f"Scenario '{scenario.name}': reinvestment assumptions {missing} not set"
            )
        months = round(float(scenario.reinvestment_term_years or 0.0) * 12)
        maturity = add_months(as_of, months)
        notes_maturity = self.terms.stated_maturity
        if notes_maturity is not None and maturity >= notes_maturity:
            maturity = add_months(notes_maturity, -6)
        terms = LoanTerms(
            loan_id=f"RI-{period:03d}-{lot:02d}",
            obligor=f"Reinvestment Obligor {period:03d}-{lot:02d}",
            original_par=par,
            maturity_date=maturity,
            rate_type=RateType.FLOATING,
            spread_bps=scenario.reinvestment_spread_bps,
            reference_rate_floor=scenario.reinvestment_floor,
            day_count=DayCountConvention.ACT_360,
            payment_frequency_months=3,
            industry=REINVESTMENT_INDUSTRIES[(period + lot) % len(REINVESTMENT_INDUSTRIES)],
            rating_sp=scenario.reinvestment_rating,
            rating_fitch=scenario.reinvestment_rating,
            is_senior_secured=True,
            lien="first_lien",
            is_cov_lite=False,
            country="US",
            purchase_price=float(scenario.reinvestment_price or 1.0),
            acquisition_date=as_of,
            agency_recovery_rate=scenario.reinvestment_recovery_rate,
            data_status=VerificationStatus.SYNTHETIC,
        )
        return Loan(terms, LoanState(current_par=par, market_price=scenario.performing_price))

    def reinvest(
        self, cash: Money, state: TransactionState, scenario: ScenarioAssumptions, as_of: date
    ) -> Money:
        """Purchase assets with ``cash`` under scenario reinvestment assumptions.

        Cash is split into lots of at most ``lot_fraction`` x Target Initial Par
        (par terms). Each lot is checked pro forma; a failing lot is not bought
        and its cash stays uninvested. Output: cash spent (purchase cost).
        State mutation: yes (adds loans to ``state.pool``). Account debits are
        made by the caller.
        """
        if cash <= 0.01 or not scenario.manager_reinvests:
            return 0.0
        price = float(scenario.reinvestment_price or 0.0)
        if price <= 0:
            raise MissingAssumptionError(f"Scenario '{scenario.name}': reinvestment_price not set")
        target = (
            self.terms.collateral_terms.target_initial_par
            if self.terms.collateral_terms and self.terms.collateral_terms.target_initial_par
            else state.pool.calculate_par_balance() or cash
        )
        lot_par_cap = max(self.lot_fraction * target, 1.0)
        remaining_cash = cash
        spent = 0.0
        lot = 1
        while remaining_cash > 0.01 and lot <= 999:
            par = min(remaining_cash / price, lot_par_cap)
            candidate = self.build_candidate(par, scenario, as_of, state.period + 1, lot)
            if self.evaluate_purchase(candidate, state, as_of, remaining_cash):
                state.pool.add_loan(candidate)
                cost = par * price
                spent += cost
                remaining_cash -= cost
            else:
                break
            lot += 1
        return spent


__all__ = ["REINVESTMENT_INDUSTRIES", "ReinvestmentManager"]
