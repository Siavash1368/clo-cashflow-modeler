"""The period-step transaction engine.

Conceptual interface::

    next_state, period_cashflows = engine.step(current_state, deal_terms, scenario)

    (S_{t+1}, CF_t) = F(S_t, Theta, X_t)

Sequence of one step (MFIC Collection Period / Determination Date / Payment
Date mechanics, Indenture §1.1 and §11.1):

1. **Dates** — Payment Date ``t``; Interest Accrual Period ``[PD_{t-1}, PD_t)``
   (first: from the Closing Date); Collection Period from the previous
   Determination Date to this one (tenth Business Day before the Payment Date;
   the final Collection Period ends on the Stated Maturity).
2. **Lifecycle** — Reinvestment Period status on the Payment Date (inclusive
   end); Optional Redemption feasibility; Stated Maturity.
3. **Collateral** — rating migration, defaults, recoveries, interest,
   scheduled principal and prepayments over the Collection Period; collateral
   is liquidated on a Redemption Date or at Stated Maturity.
4. **Accounts** — Interest / Principal Proceeds deposited to the collection
   subaccounts.
5. **Obligations** — note interest accrued and recorded as due; fees and
   expenses due (incl. Administrative Expense Cap).
6. **Coverage tests** on the Determination Date (pre-payment balances).
7. **Waterfalls** — interest then principal Priority of Payments, or the
   enforcement priority after acceleration / at Stated Maturity.
8. **Reinvestment** of cash released by the principal waterfall.
9. **Post-payment state** — interest deferral (deferrable classes),
   Events of Default (§5.1(a) interest non-payment, §5.1(g) par test),
   acceleration (scenario assumption), unpaid fees carried, paid-off loans removed.
10. **Validation** — cash conservation, par and note roll-forwards, balance
    sign checks (stored on the period).
11. **Result** — a populated :class:`PeriodCashflows` and the new state.

The input state is never mutated (``TransactionState.copy``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from clo_modeler.collateral.engine import CollateralCashflowEngine
from clo_modeler.compliance.concentration import ConcentrationTests
from clo_modeler.compliance.eligibility import EligibilityCriteria, EligibilityTests
from clo_modeler.compliance.metrics import PortfolioMetrics
from clo_modeler.compliance.quality import CollateralQualityTests
from clo_modeler.core.conventions import DayCountConvention, Money, year_fraction
from clo_modeler.core.results import CheckOutcome, PeriodCashflows, SimulationResult
from clo_modeler.core.scenario import ScenarioAssumptions
from clo_modeler.core.state import TransactionState
from clo_modeler.core.terms import DealTerms
from clo_modeler.coverage.adjustments import CollateralAdjustments
from clo_modeler.coverage.calculator import CoverageCalculator, CoverageInputs
from clo_modeler.coverage.ic import ICTest
from clo_modeler.coverage.oc import OCTest
from clo_modeler.liabilities.accounts import (
    INTEREST_COLLECTION,
    PRINCIPAL_COLLECTION,
    SUPPLEMENTAL_RESERVE,
)
from clo_modeler.lifecycle.events import EventType, TransactionEvent
from clo_modeler.lifecycle.reinvestment import ReinvestmentManager
from clo_modeler.validation.financial import FinancialValidator
from clo_modeler.waterfall.priority import (
    EnforcementWaterfall,
    InterestWaterfall,
    PrincipalWaterfall,
)
from clo_modeler.waterfall.rules import WaterfallContext, WaterfallResult

ACT360 = DayCountConvention.ACT_360
THIRTY360 = DayCountConvention.THIRTY_360


@dataclass(slots=True)
class CLOEngine:
    """Composes the components that advance a transaction by one period.

    Attributes:
        collateral_engine: Projects and classifies collateral cash.
        interest_waterfall / principal_waterfall / enforcement_waterfall: Priorities.
        oc_tests / ic_tests: Coverage tests (empty = use ``terms`` tests).
        reinvestment: Reinvestment manager (``None`` = no reinvestment modeled).
        concentration / quality: Portfolio tests evaluated each period (optional).
        validator: Financial-invariant validator run every period (optional).
        raise_on_validation_failure: Raise instead of only recording failures.

    State ownership: none. The engine is stateless between calls; all mutable
    state lives in ``TransactionState``.
    """

    collateral_engine: CollateralCashflowEngine
    interest_waterfall: InterestWaterfall
    principal_waterfall: PrincipalWaterfall
    enforcement_waterfall: EnforcementWaterfall
    oc_tests: tuple[OCTest, ...] = ()
    ic_tests: tuple[ICTest, ...] = ()
    reinvestment: ReinvestmentManager | None = None
    concentration: ConcentrationTests | None = None
    quality: CollateralQualityTests | None = None
    validator: FinancialValidator | None = field(default_factory=FinancialValidator)
    raise_on_validation_failure: bool = False

    # ------------------------------------------------------------ factory
    @classmethod
    def from_terms(cls, terms: DealTerms) -> CLOEngine:
        """Build an engine whose components are configured from ``terms``."""
        ct = terms.collateral_terms
        discount = (
            (ct.discount_threshold_high_rating or 0.0, ct.discount_threshold_low_rating or 0.0)
            if ct is not None
            else (0.0, 0.0)
        )
        concentration = (
            ConcentrationTests(
                terms.concentration_limits,
                source="Indenture §1.1 'Concentration Limitations'"
                if terms.model_type == "transaction_specific"
                else "illustrative configuration",
                discount_thresholds=discount,
            )
            if terms.concentration_limits
            else None
        )
        eligibility = EligibilityTests(
            EligibilityCriteria(
                max_maturity=terms.stated_maturity,
                allowed_liens=frozenset({"first_lien"}),
                source="observable subset of the Eligibility Criteria",
            )
        )
        quality = CollateralQualityTests(terms.quality_tests) if terms.quality_tests else None
        return cls(
            collateral_engine=CollateralCashflowEngine(),
            interest_waterfall=InterestWaterfall(),
            principal_waterfall=PrincipalWaterfall(),
            enforcement_waterfall=EnforcementWaterfall(),
            reinvestment=ReinvestmentManager(terms, eligibility, concentration),
            concentration=concentration,
            quality=quality,
        )

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _period_dates(
        terms: DealTerms, state: TransactionState, period: int
    ) -> tuple[date, date, date, date, bool]:
        """``(payment_date, accrual_start, collection_start, collection_end, is_final)``."""
        schedule = terms.payment_dates()
        if period > len(schedule):
            raise IndexError(f"period {period} is beyond the Stated Maturity schedule")
        payment_date = schedule[period - 1]
        closing = terms.require("closing_date")
        accrual_start = closing if period == 1 else schedule[period - 2]
        collection_start = state.last_determination_date or closing
        is_final = period == len(schedule)
        collection_end = payment_date if is_final else terms.determination_date(payment_date)
        return payment_date, accrual_start, collection_start, collection_end, is_final

    @staticmethod
    def _fees_due(
        terms: DealTerms,
        state: TransactionState,
        scenario: ScenarioAssumptions,
        accrual_start: date,
        payment_date: date,
        fee_basis: Money,
    ) -> dict[str, Money]:
        """Fees and expenses due on the Payment Date (incl. unpaid carry-forward).

        Administrative Expense Cap (MFIC §1.1): ``bps x Fee Basis Amount x ACT/360
        + fixed x 30/360``; the three-period carry-forward proviso is not
        modeled (A-019). Management fees: ``bps x Fee Basis Amount x ACT/360``.
        Actual Administrative Expenses and taxes are scenario assumptions.
        """
        fees = terms.fees
        if fees is None:
            raise ValueError("fee terms are required")
        act = year_fraction(accrual_start, payment_date, ACT360)
        thirty = year_fraction(accrual_start, payment_date, THIRTY360)
        carry = state.unpaid_fees
        admin_actual = scenario.admin_expenses_annual * thirty + carry.get("admin", 0.0)
        cap = (fees.admin_expense_cap_bps or 0.0) / 10_000 * fee_basis * act + (
            fees.admin_expense_cap_fixed_annual or 0.0
        ) * thirty
        capped = min(admin_actual, cap)
        due = {
            "taxes": scenario.taxes_per_period + carry.get("taxes", 0.0),
            "admin_capped": capped,
            "admin_excess": max(admin_actual - capped, 0.0),
            "senior_management_fee": (fees.senior_management_fee_bps or 0.0)
            / 10_000
            * fee_basis
            * act
            + carry.get("senior_management_fee", 0.0),
            "subordinated_management_fee": (fees.subordinated_management_fee_bps or 0.0)
            / 10_000
            * fee_basis
            * act
            + carry.get("subordinated_management_fee", 0.0),
        }
        return due

    # --------------------------------------------------------------- step
    def step(
        self,
        state: TransactionState,
        terms: DealTerms,
        scenario: ScenarioAssumptions,
    ) -> tuple[TransactionState, PeriodCashflows]:
        """Advance one payment period (see module docstring for the sequence).

        Output: ``(next_state, period_cashflows)``.
        State mutation: none on the input — operates on a copy.
        """
        if state.terminated:
            raise ValueError("transaction already terminated")
        before = state
        s = state.copy()
        s.accounts.clear_ledger()
        period = s.period + 1
        payment_date, accrual_start, coll_start, coll_end, is_final = self._period_dates(
            terms, s, period
        )
        ref = scenario.reference_rate(period)
        cs = s.capital_structure
        pc = PeriodCashflows(
            period=period,
            payment_date=payment_date,
            accrual_start=accrual_start,
            accrual_end=payment_date,
            collection_start=coll_start,
            collection_end=coll_end,
            reference_rate=ref,
        )
        events: list[TransactionEvent] = []

        def record(kind: EventType, text: str, section: str | None = None, **data: object) -> None:
            events.append(TransactionEvent(kind, payment_date, period, text, section, dict(data)))
            pc.events.append(f"{kind.value}: {text}")

        if self.concentration is not None:
            self.concentration.defaulted_price = scenario.defaulted_price

        opening_interest = s.accounts.balances[INTEREST_COLLECTION]
        opening_principal = s.accounts.balances[PRINCIPAL_COLLECTION]
        pc.opening_cash = opening_interest + opening_principal
        begin_par = s.pool.calculate_par_balance()
        begin_defaulted = s.pool.defaulted_balance()
        fee_basis = begin_par + begin_defaulted + opening_principal

        # ---- 2. lifecycle
        reinvest_mgr = self.reinvestment
        in_rp = (
            reinvest_mgr.is_reinvestment_period(payment_date, s, scenario)
            if reinvest_mgr is not None
            else False
        )
        if s.in_reinvestment_period and not in_rp and not s.reinvestment_terminated:
            s.reinvestment_terminated = True
            record(
                EventType.END_OF_REINVESTMENT_PERIOD,
                "Reinvestment Period ended",
                "Indenture §1.1 'Reinvestment Period'",
            )
        is_redemption = False
        if (
            scenario.optional_redemption_date is not None
            and not s.accelerated
            and not is_final
            and payment_date >= scenario.optional_redemption_date
            and (terms.non_call_period_end is None or payment_date >= terms.non_call_period_end)
        ):
            is_redemption = True  # feasibility checked after collections
        if is_redemption:
            in_rp = False
        s.in_reinvestment_period = in_rp

        # ---- 3. collateral
        raw = self.collateral_engine.project_period(
            s.pool, coll_start, coll_end, scenario, period, reference_rate=ref
        )
        sold_par = sold_defaulted = liquidation_loss = 0.0
        if is_redemption:
            liquidation_value = sum(
                loan.state.current_par * scenario.liquidation_price
                + loan.state.defaulted_par * scenario.defaulted_price
                for loan in s.pool
            )
            secured = sum(
                t.state.current_balance
                + t.state.interest_shortfall
                + t.accrue_interest(accrual_start, payment_date, ref)
                for t in cs.secured
            )
            cash_available = (
                liquidation_value
                + raw["interest"]
                + raw["scheduled_principal"]
                + raw["prepayment"]
                + raw["recovery"]
                + pc.opening_cash
            )
            if cash_available < secured:
                is_redemption = False
                record(
                    EventType.OPTIONAL_REDEMPTION,
                    "Optional Redemption not feasible: proceeds below Redemption Prices",
                    "Indenture §9.2(b)",
                    shortfall=secured - cash_available,
                )
        if is_redemption or is_final:
            sold_par = s.pool.calculate_par_balance()
            sold_defaulted = s.pool.defaulted_balance()
            proceeds = 0.0
            for loan in s.pool:
                before_loss = loan.state.cumulative_realized_loss
                proceeds += loan.liquidate(scenario.liquidation_price, scenario.defaulted_price)
                liquidation_loss += loan.state.cumulative_realized_loss - before_loss
            raw["sale_proceeds"] = proceeds
            if is_redemption:
                record(
                    EventType.OPTIONAL_REDEMPTION,
                    "Optional Redemption in whole; collateral sold",
                    "Indenture §9.2(a)(i)",
                    proceeds=proceeds,
                )
            else:
                record(
                    EventType.STATED_MATURITY,
                    "Stated Maturity; remaining collateral sold",
                    "Indenture §11.1(a)(iii)",
                    proceeds=proceeds,
                )
        interest_p, principal_p = self.collateral_engine.classify_proceeds(raw)
        pc.interest_proceeds = interest_p
        pc.principal_proceeds = principal_p
        s.accounts.deposit(INTEREST_COLLECTION, sum(interest_p.values()), "Interest Proceeds")
        s.accounts.deposit(PRINCIPAL_COLLECTION, sum(principal_p.values()), "Principal Proceeds")

        # ---- 5. obligations
        fee_due = self._fees_due(terms, s, scenario, accrual_start, payment_date, fee_basis)
        interest_due: dict[str, Money] = {}
        for t in cs.secured:
            due = t.accrue_interest(accrual_start, payment_date, ref)
            interest_due[t.tranche_id] = due
            t.record_interest_due(due)
        pc.tranche_interest_due = dict(interest_due)

        # ---- 6. coverage tests (Determination Date, pre-payment balances)
        principal_cash = s.accounts.balances[PRINCIPAL_COLLECTION]
        adjustments = CollateralAdjustments(
            s.pool,
            terms.collateral_terms,
            defaulted_price=scenario.defaulted_price,
            stated_maturity=terms.stated_maturity,
            as_of=coll_end,
        )
        oc_tests = self.oc_tests or terms.oc_tests
        ic_tests = self.ic_tests or terms.ic_tests
        calculator = CoverageCalculator(oc_tests, ic_tests, terms.note_payment_sequence)
        adjusted_par = adjustments.calculate_adjusted_par(principal_cash) if oc_tests else 0.0
        inputs = CoverageInputs(
            adjusted_par=adjusted_par,
            collateral_interest=sum(interest_p.values()),
            senior_expenses=fee_due["taxes"]
            + fee_due["admin_capped"]
            + fee_due["senior_management_fee"],
            interest_due=interest_due,
        )
        outcomes = calculator.evaluate(cs, inputs, period) if (oc_tests or ic_tests) else []
        pc.coverage_tests = outcomes
        failing = calculator.failing_groups(outcomes)
        if failing:
            record(
                EventType.COVERAGE_TEST_FAILURE,
                f"Coverage Tests failing: {', '.join(sorted(failing))}",
                "Indenture §11.1(a)(i)(F),(H),(K)",
                groups=sorted(failing),
            )
        eod_par = terms.eod_par_test
        if eod_par is not None:
            senior = cs.get(eod_par.tranche_id).state.current_balance
            if senior > 1e-6:
                numerator = (
                    s.pool.calculate_par_balance()
                    + principal_cash
                    + (s.pool.defaulted_balance() * scenario.defaulted_price)
                )
                ratio = numerator / senior
                pc.coverage_tests.append(
                    CheckOutcome(
                        "Event of Default par ratio",
                        ratio,
                        eod_par.threshold,
                        ratio >= eod_par.threshold,
                        f"(CPA + MV of Defaulted) / Class {eod_par.tranche_id} = {ratio:.4%}",
                        margin=ratio - eod_par.threshold,
                        source=eod_par.source_section,
                        category="event_of_default",
                    )
                )
        if self.concentration is not None:
            pc.compliance_tests.extend(self.concentration.evaluate(s.pool, principal_cash))
        if self.quality is not None:
            pc.compliance_tests.extend(
                self.quality.evaluate(
                    PortfolioMetrics(s.pool), coll_end, terms.wal_test_limit(payment_date)
                )
            )

        # ---- 7. waterfalls
        context = WaterfallContext(
            period=period,
            payment_date=payment_date,
            in_reinvestment_period=in_rp,
            is_redemption_date=is_redemption,
            rating_confirmation_failure=scenario.rating_confirmation_failure,
            fee_due=fee_due,
            reserve_amount=scenario.supplemental_reserve_per_period if in_rp else 0.0,
            manager_reinvests=scenario.manager_reinvests and reinvest_mgr is not None,
            note_payment_sequence=terms.note_payment_sequence,
            coverage=calculator if (oc_tests or ic_tests) else None,
            coverage_inputs=inputs,
            failing_groups=failing,
        )
        results: list[WaterfallResult] = []
        enforcement = s.accelerated or is_final
        if enforcement:
            pc.lifecycle = "stated_maturity" if is_final and not s.accelerated else "enforcement"
            cash = s.accounts.withdraw_all(INTEREST_COLLECTION, "to Payment Account")
            cash += s.accounts.withdraw_all(PRINCIPAL_COLLECTION, "to Payment Account")
            res = self.enforcement_waterfall.execute(cash, s, terms, period, context)
            results.append(res)
            if res.remaining_cash > 0:
                s.accounts.deposit(PRINCIPAL_COLLECTION, res.remaining_cash, "retained")
        else:
            pc.lifecycle = (
                "optional_redemption"
                if is_redemption
                else ("reinvestment" if in_rp else "amortization")
            )
            icash = s.accounts.withdraw_all(INTEREST_COLLECTION, "to Payment Account")
            res_i = self.interest_waterfall.execute(icash, s, terms, period, context)
            results.append(res_i)
            if res_i.remaining_cash > 0:
                s.accounts.deposit(INTEREST_COLLECTION, res_i.remaining_cash, "retained")
            pcash = s.accounts.withdraw_all(PRINCIPAL_COLLECTION, "to Payment Account")
            res_p = self.principal_waterfall.execute(pcash, s, terms, period, res_i, context)
            results.append(res_p)
            retained = res_p.remaining_cash
            # ---- 8. reinvestment
            if res_p.reinvestment_cash > 0 and reinvest_mgr is not None:
                par_before = s.pool.calculate_par_balance()
                spent = reinvest_mgr.reinvest(res_p.reinvestment_cash, s, scenario, payment_date)
                pc.collateral_purchases = spent
                pc.collateral["purchased_par"] = s.pool.calculate_par_balance() - par_before
                retained += res_p.reinvestment_cash - spent
                if spent > 0:
                    record(
                        EventType.COLLATERAL_PURCHASE,
                        f"Reinvested {spent:,.0f} of Principal Proceeds",
                        "Indenture §11.1(a)(ii)(L), §12.2",
                        cost=spent,
                    )
            if retained > 0:
                s.accounts.deposit(PRINCIPAL_COLLECTION, retained, "retained / uninvested")

        for res in results:
            for key, value in res.fees_paid.items():
                pc.fees_paid[key] = pc.fees_paid.get(key, 0.0) + value
            for target, source in (
                (pc.tranche_interest_paid, res.interest_paid),
                (pc.tranche_principal_paid, res.principal_paid),
                (pc.tranche_deferred_interest_paid, res.deferred_interest_paid),
            ):
                for key, value in source.items():
                    target[key] = target.get(key, 0.0) + value
            pc.subordinated_distributions += res.residual_paid
            pc.reserve_deposits += res.reserve_deposits
            pc.waterfall_trace.extend(res.trace)
        if pc.reserve_deposits > 0:
            s.accounts.deposit(SUPPLEMENTAL_RESERVE, pc.reserve_deposits, "Supplemental Reserve")
        diverted = pc.diverted_interest()
        if diverted > 0:
            record(
                EventType.CASH_DIVERSION,
                f"{diverted:,.0f} of Interest Proceeds diverted to note principal",
                "Indenture §11.1(a)(i)",
                amount=diverted,
            )

        # ---- 9. post-payment state: deferral, EoD, fees carried
        senior_outstanding = False
        for t in cs.secured:
            shortfall = t.state.interest_shortfall
            if shortfall > 1e-6 and t.terms.is_deferrable and senior_outstanding:
                pc.tranche_interest_deferred[t.tranche_id] = t.defer_interest()
                record(
                    EventType.INTEREST_DEFERRAL,
                    f"Class {t.tranche_id} interest deferred: {shortfall:,.0f}",
                    "Indenture §2.7(a)",
                )
            if t.state.current_balance > 1e-6 or t.state.interest_shortfall > 1e-6:
                senior_outstanding = True
        controlling = cs.controlling_class()
        eod_reasons = []
        for t in cs.secured:
            protected = (not t.terms.is_deferrable) or t.tranche_id == controlling
            if protected and t.state.interest_shortfall > 1.0:
                eod_reasons.append(f"interest non-payment on Class {t.tranche_id}")
        for check in pc.coverage_tests:
            if check.category == "event_of_default" and check.passed is False:
                eod_reasons.append("Event of Default par ratio below threshold")
        if eod_reasons and not s.event_of_default and not (is_final or is_redemption):
            s.event_of_default = True
            record(EventType.EVENT_OF_DEFAULT, "; ".join(eod_reasons), "Indenture §5.1")
            if scenario.accelerate_on_eod:
                s.accelerated = True
                s.in_reinvestment_period = False
                s.reinvestment_terminated = True
                record(
                    EventType.ACCELERATION,
                    "Maturity accelerated by the Controlling Class (assumption)",
                    "Indenture §5.2(a)",
                )
        s.unpaid_fees = {
            key: value
            for key, value in {
                "taxes": fee_due["taxes"],
                "admin": fee_due["admin_capped"] + fee_due["admin_excess"],
                "senior_management_fee": fee_due["senior_management_fee"],
                "subordinated_management_fee": fee_due["subordinated_management_fee"],
            }.items()
            if value > 1e-6
        }

        # ---- collateral roll-forward and balances
        pc.collateral.update(
            {
                "beginning_par": begin_par,
                "beginning_defaulted_par": begin_defaulted,
                "defaults": raw["default"],
                "scheduled_principal": raw["scheduled_principal"],
                "prepayments": raw["prepayment"],
                "recoveries": raw["recovery"],
                "realized_losses": raw["realized_loss"] + liquidation_loss,
                "recovery_losses": raw["realized_loss"],
                "sold_par": sold_par,
                "sold_defaulted_par": sold_defaulted,
                "sale_proceeds": raw.get("sale_proceeds", 0.0),
                "interest_collected": raw["interest"],
                "downgrades": raw.get("downgrades", 0.0),
                "adjusted_par": adjusted_par,
            }
        )
        pc.collateral.setdefault("purchased_par", 0.0)
        pc.collateral["ending_par"] = s.pool.calculate_par_balance()
        pc.collateral["ending_defaulted_par"] = s.pool.defaulted_balance()
        pc.tranche_balances = {t.tranche_id: t.state.current_balance for t in cs}
        pc.tranche_interest_shortfall = {
            t.tranche_id: t.state.interest_shortfall for t in cs.secured
        }
        pc.closing_cash = (
            s.accounts.balances[INTEREST_COLLECTION] + s.accounts.balances[PRINCIPAL_COLLECTION]
        )
        s.pool.remove_paid_off()

        # ---- state advance and termination
        s.period = period
        s.as_of_date = payment_date
        s.last_determination_date = coll_end
        if (
            is_final
            or is_redemption
            or (not cs.secured_notes_outstanding() and len(s.pool) == 0 and pc.closing_cash <= 0.01)
        ):
            s.terminated = True
            record(EventType.TERMINATION, "Transaction terminated", None)
        s.events.extend(events)

        # ---- 10. validation
        if self.validator is not None:
            pc.validation = self.validator.validate_period(before, s, pc)
            if self.raise_on_validation_failure:
                self.validator.raise_on_failure(pc.validation)
        return s, pc

    # ---------------------------------------------------------------- run
    def run(
        self,
        initial_state: TransactionState,
        terms: DealTerms,
        scenario: ScenarioAssumptions,
        max_periods: int | None = None,
    ) -> SimulationResult:
        """Repeat ``step`` until Stated Maturity, full redemption or ``max_periods``.

        Output: ``SimulationResult``. State mutation: none on ``initial_state``.
        """
        result = SimulationResult(
            deal_id=terms.deal_id,
            scenario_name=scenario.name,
            tranche_ids=tuple(t.tranche_id for t in terms.tranches),
            subordinated_ids=tuple(t.tranche_id for t in terms.subordinated_tranches),
            original_balances={
                t.tranche_id: float(t.original_balance or 0.0) for t in terms.tranches
            },
            closing_date=terms.closing_date,
        )
        state = initial_state
        limit = max_periods if max_periods is not None else len(terms.payment_dates())
        while not state.terminated and state.period < limit:
            state, period_cf = self.step(state, terms, scenario)
            result.periods.append(period_cf)
        result.metadata["final_state"] = state
        result.metadata["terms_version"] = terms.version
        result.metadata["model_type"] = terms.model_type
        return result


__all__ = ["CLOEngine"]
