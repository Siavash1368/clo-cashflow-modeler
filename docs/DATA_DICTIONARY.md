# Data dictionary

## Loan tape (`data/synthetic/*.csv`, `CollateralDataLoader`)

| Column | Type | Required | Description |
|---|---|---|---|
| loan_id | str | yes | Unique identifier |
| obligor | str | yes | Borrower (concentration tests) |
| rate_type | `floating`/`fixed` | yes | Coupon type |
| maturity_date | date (ISO) | yes | Final maturity |
| original_par | float USD | yes | Par at acquisition |
| current_par | float USD | yes | Performing par (≤ original) |
| day_count | `ACT/360`, `30/360`, `ACT/365`, `ACT/ACT` | yes | Accrual basis |
| spread_bps | float | floating | Margin over SOFR |
| fixed_coupon | decimal | fixed | Coupon |
| reference_rate_floor | decimal | no | SOFR floor |
| payment_frequency_months | int | no (3) | Payment frequency |
| industry | str | no | S&P-style industry |
| country | ISO code | no (US) | Domicile |
| lien | `first_lien`, `first_lien_last_out`, `second_lien` | no | Lien |
| rating_sp / rating_fitch | S&P-style scale | no | Ratings (CCC+ or lower = CCC bucket) |
| purchase_price | fraction of par | no (1.0) | Discount Obligation test |
| agency_recovery_rate | decimal | no | Recovery input for defaulted carrying value |
| is_cov_lite | bool | no | Cov-Lite concentration |
| acquisition_date | date | no | Start of amortization schedule |
| amortization_rate_annual | decimal | no | Quarterly instalments = rate × original par / 4 |
| data_status | `synthetic`/`proxy`/`verified` | no | Row provenance (synthetic rows cannot load as verified) |

## Deal configuration (`configs/deals/*.yaml`, `DealConfig`, schema 2)

Every contractual value is a `Sourced` record: `value`, `source` (register id), `section`,
`status` (`verified` requires value + section), `note`. Groups: `identity`, `dates`, `tranches`,
`coverage_tests.oc/ic`, `event_of_default`, `fees`, `collateral_terms`, `concentration_limits`,
`collateral_quality_tests`, `wal_test_schedule`, `note_payment_sequence`, `waterfalls.interest/
principal/enforcement` (rule: `step_id`, `description`, `category`, `payee`, `condition`,
`params`, `section`, `status`), `unresolved_provisions`, `collateral` (path, provenance).

## Scenario configuration (`configs/scenarios/*.yaml`, `ScenarioConfig`)

`cpr`, `cdr`, `cpr_vector`, `cdr_vector`, `recovery_rate`, `recovery_lag_months`,
`reference_rate` (`flat`/`curve`/`ramp`, `shift`, `floor`), `reinvestment` (price, spread_bps,
term_years, floor, rating, recovery_rate), `pricing` (performing/ccc/defaulted/liquidation price),
`expenses` (admin_expenses_annual, taxes_per_period), `lifecycle` (optional_redemption_date,
accelerate_on_eod, reinvestment_period_end_override, manager_reinvests,
rating_confirmation_failure, supplemental_reserve_per_period), `default_mode`, `seed`,
`ccc_migration_rate`, `extends`.

## Extracted fields (`data/reference/mfic_extracted_fields.csv|parquet`)

| Column | Description |
|---|---|
| name | Target field (e.g. `required_oc_ratios`, `tranche.A-1.spread_bps`) |
| value | Parsed value (string form) |
| raw_text | Matched evidence (≤ 240 chars) |
| document_id / section | Source register id and definition/section |
| method | `regex`, `table`, `ai`, `manual` |
| confidence | 1.0 deterministic; 0.5 ambiguous; AI 0.6 grounded / 0.2 not grounded |
| verification_status | always `unverified` until a reviewer approves |
| candidates / note | Alternatives and review notes |

## Engine outputs

* `reports/cashflows/<deal>__<scenario>__periods.csv` — one row per Payment Date: proceeds, fees,
  note interest/principal, subordinated distributions, purchases, cash, collateral roll-forward
  (`collateral.*`), balances (`balance.*`), test values (`test.*`), events.
* `…__tranches.csv` — period × tranche: interest due/paid/deferred, deferred repaid, principal,
  residual, ending balance, shortfall, bond factor.
* `…__waterfall_trace.csv` — one row per clause: waterfall, step_id, clause, condition,
  condition_met, cash_before, amount_due, paid, unpaid, cash_after, explanation.
* `reports/compliance/…__coverage.csv`, `…__portfolio_tests.csv`; `reports/reconciliation/…__validation.csv`.
* `TransactionSnapshot` JSON: deal_id, as_of_date, source_ids, provenance, created_at,
  content_hash, payload (period, last_determination_date, loans, tranches, accounts).
