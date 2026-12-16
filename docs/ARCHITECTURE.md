# Architecture

**Status:** interfaces defined; behaviour NOT STARTED.

## Central interface

```
Next State, Period Cashflows = Engine(Current State, Deal Terms, Scenario Inputs)
```

```python
next_state, period_cf = CLOEngine.step(state: TransactionState,
                                       terms: DealTerms,
                                       scenario: ScenarioAssumptions)
```

Three kinds of input are kept strictly apart:

| Kind | Class | Mutability | Origin |
|---|---|---|---|
| Contractual terms | `DealTerms`, `LoanTerms`, `TrancheTerms`, `PaymentRule`, `OCTest`, `ICTest` | Immutable (frozen dataclasses) | Indenture / credit agreements |
| Transaction state | `TransactionState` → `CollateralPool`, `CapitalStructure`, `TransactionAccounts`, `LoanState`, `TrancheState` | Mutable | Trustee reports / simulation |
| Scenario assumptions | `ScenarioAssumptions` | Immutable | Analyst |

## How the pieces relate

- **Contractual terms** parameterise every calculation; they never change in a run.
- **Collateral** (`Loan`, `CollateralPool`, `CollateralCashflowEngine`) generates cash:
  interest, scheduled principal, prepayments, defaults and recoveries.
- **Proceeds classification** turns raw collections into Interest Proceeds and Principal
  Proceeds exactly as the indenture defines them.
- **Liabilities** (`Tranche`, `CapitalStructure`, `TransactionAccounts`) record what is owed
  and what is paid.
- **Transaction state** aggregates collateral, liabilities and accounts at one date.
- **Scenario assumptions** drive the uncertain inputs (CPR, CDR, recovery, rates, reinvestment).
- **Coverage tests** (`CollateralAdjustments`, `OCTest`, `ICTest`) measure protection; their
  failure *changes the waterfall's path* (cash diverted to senior paydown).
- **Portfolio compliance** (`PortfolioMetrics`, concentration, eligibility, quality tests)
  constrains what may be purchased — critical during reinvestment.
- **Payment waterfalls** apply cash clause-by-clause; clauses are data (`PaymentRule`) so they
  can be audited line by line against the indenture.
- **Reinvestment** (`ReinvestmentManager`) recycles principal proceeds while permitted.
- **Simulation** (`CLOEngine`, `SimulationRunner`) loops `step` over periods.
- **Validation** (`FinancialValidator`, `ContractualValidator`, `ReconciliationEngine`)
  checks invariants, traceability, and agreement with trustee data.
- **Reporting** (`TrancheAnalytics`, `ScenarioRunner`, `ReportGenerator`) summarises results.

## Component diagram

```mermaid
flowchart TB
    subgraph core
        DT[DealTerms]
        TS[TransactionState]
        SA[ScenarioAssumptions]
        PC[PeriodCashflows]
        SR[SimulationResult]
    end
    subgraph collateral
        L[Loan] --> CP[CollateralPool]
        CCE[CollateralCashflowEngine]
    end
    subgraph liabilities
        T[Tranche] --> CS[CapitalStructure]
        TA[TransactionAccounts]
    end
    subgraph coverage
        CA[CollateralAdjustments] --> OC[OCTest]
        IC[ICTest]
    end
    subgraph compliance
        PM[PortfolioMetrics] --> CQT[CollateralQualityTests]
        CT[ConcentrationTests]
        ET[EligibilityTests]
    end
    subgraph waterfall
        PR[PaymentRule] --> IW[InterestWaterfall]
        PR --> PW[PrincipalWaterfall]
        PR --> EW[EnforcementWaterfall]
    end
    subgraph lifecycle
        RM[ReinvestmentManager]
        TE[TransactionEvent]
    end
    subgraph engine
        E[CLOEngine]
        RUN[SimulationRunner]
    end
    TS --> CP & CS & TA
    E --> CCE & IW & PW & EW & OC & IC & RM
    RUN --> E
    E --> PC --> SR
    RM --> ET & CT & CQT
```

## Class diagram (ownership and composition)

```mermaid
classDiagram
    class DealTerms {
        <<frozen>>
        deal_id
        issuer_name
        closing_date
        tranches
        sources
    }
    class TransactionState {
        as_of_date
        period
        pool
        capital_structure
        accounts
        events
    }
    class ScenarioAssumptions {
        <<frozen>>
        cpr
        cdr
        recovery_rate
        reference_rate_curve
    }
    class Loan {
        terms
        state
    }
    class LoanTerms {
        <<frozen>>
    }
    class LoanState
    class CollateralPool {
        add_loan()
        remove_loan()
        calculate_par_balance()
    }
    class Tranche {
        terms
        state
    }
    class TrancheTerms {
        <<frozen>>
    }
    class TrancheState
    class CapitalStructure
    class TransactionAccounts
    class CLOEngine {
        step()
        run()
    }
    class PeriodCashflows
    class SimulationResult

    DealTerms o-- TrancheTerms
    TransactionState *-- CollateralPool
    TransactionState *-- CapitalStructure
    TransactionState *-- TransactionAccounts
    CollateralPool *-- Loan
    Loan *-- LoanTerms
    Loan *-- LoanState
    CapitalStructure *-- Tranche
    Tranche *-- TrancheTerms
    Tranche *-- TrancheState
    CLOEngine ..> TransactionState : reads / returns new
    CLOEngine ..> DealTerms : reads
    CLOEngine ..> ScenarioAssumptions : reads
    CLOEngine ..> PeriodCashflows : produces
    SimulationResult o-- PeriodCashflows
```

## Dependency rules

1. `core` imports no other subpackage at runtime (only under `TYPE_CHECKING`), so there are
   no import cycles: `core ← collateral, liabilities ← coverage, compliance ← waterfall,
   lifecycle ← engine ← analytics`. `validation`, `data` and `extraction` sit beside the model.
2. No hidden global state: every function receives what it needs; the engine is stateless.
3. Composition over inheritance: `Loan` *has* terms and state; waterfalls *have* rules.
4. Pydantic only at the boundary (`data.config`); dataclasses inside the model.

## Conventions

| Quantity | Representation |
|---|---|
| Currency | `float` USD (`Money`) — provisional, see ASSUMPTIONS A-001 |
| Rates / coupons | decimal fraction (`Rate`), 0.0525 = 5.25 % |
| Spreads | basis points (`BasisPoints`), 150 = 1.50 % |
| Ratios / test values | decimal (`Ratio`), 1.25 = 125 % |
| Dates | `datetime.date` |
| Periods | integer, 0 = closing, 1 = first Payment Date |
| Unknown contractual value | `None`, never a default |

## Architectural decisions (differences from the initial specification)

| # | Decision | Rationale |
|---|---|---|
| AD-1 | `InterestWaterfall`, `PrincipalWaterfall`, `EnforcementWaterfall` share one module (`waterfall/priority.py`); `PaymentRule` and `WaterfallResult` live in `waterfall/rules.py` | Same shape (ordered rules over cash); separate classes kept, no base class |
| AD-2 | Added `core/conventions.py` and `core/provenance.py` (`SourceReference`, `VerificationStatus`) | Units and source-traceability are cross-cutting |
| AD-3 | Added `CheckOutcome` (in `core/results.py`) as the common return type of OC/IC, compliance and validation checks | One shape for every test result; avoids a `Test*` name that pytest would try to collect |
| AD-4 | Added `data/config.py` with Pydantic `DealConfig` / `ScenarioConfig` and safe loaders | Spec requires Pydantic validation of external configuration |
| AD-5 | Added `ExtractedField` to `extraction/regex_extractor.py` | Extracted values must carry provenance and confidence |
| AD-6 | `SimulationRunner` (engine) = one deal × one scenario; `ScenarioRunner` (analytics) = many scenarios | Avoids two classes with the same responsibility |
| AD-7 | Container operations (`add_loan`, `remove_loan`, `CapitalStructure` ordering) implemented now | Non-financial plumbing needed to build state; financial aggregates remain NOT STARTED |
