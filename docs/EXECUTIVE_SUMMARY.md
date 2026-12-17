# Executive summary

**CLO Cash Flow Modeler** — a personal portfolio project demonstrating CLO cash flow modeling and
structured-finance data management on a real, publicly filed transaction.

## The business problem

A CLO model is only as reliable as its weakest translation step: legal text into parameters,
parameters into a priority of payments, collateral data into cash, and new reports into an updated
projection. Commercial platforms solve this at scale; the skills behind them are reading the
indenture precisely, encoding it traceably, and proving the cash adds up.

## The solution

A Python framework in which:

* **the contract is data** — every term of MFIC Bethesda CLO 2 (84 values) is stored with its
  indenture section and verification status; each clause of the three Priorities of Payments is
  a `PaymentRule` record interpreted by one engine;
* **state, contract and assumptions are separate** — `engine.step(state, terms, scenario)`
  returns a new state and the period's cash flows without mutating inputs;
* **every period is reconciled** — cash conservation, collateral and note roll-forwards and
  sign checks run automatically, and each payment step is written to an audit trace.

## The transaction case study

MFIC Bethesda CLO 2 LLC (closed 2025-02-24): $529.6m of notes — A-1 $304.5m (S+148), A-2 $21.0m
(S+170), B $31.5m (S+185), C $42.0m (S+230, deferrable), D $31.5m (S+375, deferrable),
Subordinated $99.1m; Reinvestment Period to April 2029; Stated Maturity January 2037; sponsor-
affiliated manager at a 0.00% fee; Class D and Subordinated Notes retained by the sponsor.
Terms were read from the SEC-filed indenture; the loan-level collateral is not public, so the
projections use a clearly labelled synthetic middle-market portfolio.

## Architecture in one line

`(S_{t+1}, CF_t) = F(S_t, Θ, X_t)`: immutable `DealTerms` Θ, mutable `TransactionState` S,
`ScenarioAssumptions` X, and a `CLOEngine` composed of collateral, coverage, waterfall,
reinvestment and validation components.

## Data and extraction workflow

SEC filings are retrieved under the fair-access policy, parsed into sections and tables, and
terms are extracted deterministically with definition-scoped patterns. On the real indenture 31 of
32 extracted terms match the verified configuration and the remaining one is flagged as
ambiguous for human review (the management-fee definition states two rates). AI extraction is
optional, provider-independent and can never mark a value verified. Snapshots version balance
data so a new trustee report updates the state, not the contract.

## Validation controls

* 13 independent benchmarks with hand calculations (e.g. a 92m/80m OC failure requiring a
  3,333,333.33 interest-funded or 20,000,000 principal-funded cure; an interest-diversion case
  leaving exactly 2,711,363.64 to the subordinated notes).
* 271 automated tests; accounting invariants pass in every period of 20 scenario runs.
* Contractual-behaviour checks (senior-first payment, deferral rules, reinvestment window,
  cure triggers).
* External: sponsor-reported Class A-1..C balance ($399.0m at 2025-12-31 and 2026-09-30) agrees.

## Key analytical results (structure verified, collateral synthetic)

* Base case (15% CPR, 2% CDR, 60% recovery, SOFR 3.75%): no coverage failures; Class A-1 WAL 5.2
  years; subordinated distributions $210.9m on $99.1m.
* 6% CDR: cumulative defaults 34%; $23.1m of interest diverted to senior paydown; all rated
  notes repaid in full.
* Severe combined stress (12% CDR for two years, 35% recovery, CCC migration): Class C/D tests fail
  from period 6, $44.4m diverted, Class D defers interest, rated notes still repaid in full,
  subordinated distributions fall to $86.9m.
* Discount margin at par equals each class's contractual spread in no-loss scenarios — an
  end-to-end consistency check of accrual, payment timing and discounting.

## Business applications

Deal onboarding from legal documents; periodic projection refresh from new data; scenario and
covenant-breach analysis; model QA through traceable waterfalls and reconciliation; data-quality
gates for extracted terms.

## Known limitations

Synthetic collateral; no trustee-report reconciliation; matrix-based agency quality tests,
agency recovery tables and several redemption/refinancing mechanics are not modeled (each is listed
explicitly). Developed with substantial AI assistance; evidence of correctness is the test suite,
benchmarks and the extraction cross-check, not a third-party model comparison.
