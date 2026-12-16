# Data dictionary

Units follow `clo_modeler/core/conventions.py`. "Required by" lists the components expected
to consume a field; confirm against the indenture in Phase 1.

## Loan-level collateral (`LoanTerms` / `LoanState`)

| Field | Type | Unit | Description | Required by | Source |
|---|---|---|---|---|---|
| `loan_id` | str | — | Unique obligation identifier (LoanX / internal) | all | Loan tape |
| `obligor` | str | — | Borrower name | concentration | Loan tape |
| `original_par` | float | USD | Par at acquisition | cash flows | Loan tape |
| `current_par` | float | USD | Outstanding principal | cash flows, OC | Trustee report |
| `maturity_date` | date | — | Final maturity | WAL, cash flows | Loan tape |
| `rate_type` | enum | fixed/floating | Coupon type | cash flows | Loan tape |
| `spread_bps` | float | bps | Margin over reference rate | WAS, cash flows | Loan tape |
| `fixed_coupon` | float | decimal | Fixed coupon | cash flows | Loan tape |
| `reference_rate_floor` | float | decimal | Floor on reference rate | cash flows | Loan tape |
| `day_count` | enum | — | Accrual convention | cash flows | Loan tape |
| `industry` | str | — | Industry classification | concentration, diversity | Loan tape |
| `rating_moodys` / `rating_sp` | str | — | Ratings | WARF, CCC, WARR | Trustee report |
| `is_senior_secured` | bool | — | Lien status | concentration | Loan tape |
| `market_price` | float | fraction of par | Price | CCC / defaulted adjustments | Trustee report |
| `is_defaulted` | bool | — | Defaulted Obligation flag | OC, cash flows | Trustee report |

## Tranche (`TrancheTerms` / `TrancheState`)

| Field | Type | Unit | Description |
|---|---|---|---|
| `tranche_id` | str | — | Class designation |
| `priority_rank` | int | — | 1 = most senior |
| `original_balance` | float | USD | Initial principal |
| `spread_bps` / `fixed_coupon` | float | bps / decimal | Coupon terms |
| `is_deferrable` | bool | — | May defer interest |
| `current_balance` | float | USD | Outstanding principal |
| `deferred_interest` | float | USD | Deferred / capitalised interest |
| `interest_shortfall` | float | USD | Unpaid current interest |

## Scenario (`ScenarioAssumptions`)

| Field | Unit | Description |
|---|---|---|
| `cpr`, `cdr` | annual decimal | Prepayment / default rates |
| `recovery_rate` | decimal | Recovery fraction |
| `recovery_lag_months` | months | Default-to-recovery lag |
| `reference_rate_curve` | decimal per period | Projected reference rate |
| `reinvestment_price` | fraction of par | Reinvestment purchase price |
| `reinvestment_spread_bps` | bps | Spread of reinvested assets |

## Period outputs (`PeriodCashflows`)

| Field | Unit | Description |
|---|---|---|
| `interest_proceeds` / `principal_proceeds` | USD by category | Collections as classified by the indenture |
| `tranche_interest_paid` / `tranche_principal_paid` / `tranche_interest_deferred` | USD by tranche | Liability-side payments |
| `fees_paid` | USD by payee | Fees and expenses |
| `coverage_tests` / `compliance_tests` | `CheckOutcome` list | Test results |
| `waterfall_trace` | records | Step-by-step debugging trail |

## Provenance labels

`verified`, `unverified`, `proxy`, `synthetic`, `assumption` — see `VerificationStatus`.
