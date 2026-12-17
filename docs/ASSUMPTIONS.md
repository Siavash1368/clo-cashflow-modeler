# Assumptions register

Modeling assumptions are decisions not dictated by the documents. Each has an id, rationale and
review trigger. Contractual terms do **not** belong here (see
[TRANSACTION_SPECIFICATION.md](TRANSACTION_SPECIFICATION.md)).

## Conventions and mechanics

| ID | Assumption | Rationale | Status |
|---|---|---|---|
| A-001 | Currency amounts are unrounded `float` USD; rounding only in reports | Speed / NumPy interop; float error is far below one cent at deal size | Adopted |
| A-002 | Conservation tolerance USD 0.01 per check | Observed worst difference < 1e-6 | Adopted |
| A-003 | Rates as decimals, spreads in bps, ratios as decimals; percentages converted at I/O | Removes unit ambiguity | Adopted |
| A-004 | Period 0 = closing; period 1 = first Payment Date | Consistent indexing | Adopted |
| A-005 | Annual CPR/CDR -> period probability `1 - (1 - x)^t`, `t = collection-period days / 365` (SMM/MDR with t = 1/12) | Preserves annual survival under compounding | Adopted |
| A-006 | No credit-rating assignment; ratings are inputs | Out of scope | Adopted |
| A-011 | Weekend-only business-day calendar (no U.S. holidays) | Holiday calendars not needed for the demonstration; dates may differ by a day around holidays | Adopted |
| A-012 | Within-period event order: default (on beginning par, dated at period start) -> recovery receipts -> interest on surviving par -> scheduled principal -> prepayment on remaining par | Competing-risk convention that avoids double counting; defaults stop accruing for the whole period (conservative) | Adopted |
| A-013 | WAS/WAC/WAL/WARR par-weighted over performing loans; WARF uses an illustrative idealized factor scale; diversity = effective number of obligors (1/HHI) | Agency methodologies (Fitch matrix, S&P CDO Monitor) are proprietary / election-dependent | Adopted, labelled illustrative |
| A-014 | One loan-level `agency_recovery_rate` input stands in for both the S&P Recovery Amount and the Fitch Recovery Rate in the defaulted-obligation carrying value; Defaulted Obligation Balance for concentration tests = par x min(recovery, defaulted price) | Agency recovery tables not reproduced | Adopted |
| A-015 | Pro-forma IC after a cure paydown scales each class's current interest by its post/pre-paydown balance ratio | "Pro forma" recomputation convention; indenture does not prescribe the arithmetic | Adopted |
| A-016 | Discount Obligation cure (30 days >= 90%) and swap-purchase exception not modeled | Needs daily price history | Adopted (unresolved provision) |
| A-017 | Revolver Funding / Expense Reserve accounts not modeled; Payment Account is a pass-through | No revolvers in the synthetic pool | Adopted |
| A-018 | Investment Criteria reduced to observable eligibility + Concentration Limitations (maintain-or-improve); reinvestment in lots <= 1% of target par | Legal criteria not observable from a tape | Adopted |
| A-019 | Administrative Expense Cap without the three-period carry-forward proviso | Conservative (lower cap); immaterial when expenses are below cap | Adopted (unresolved provision) |
| A-020 | Synthetic portfolios (`data/synthetic/`): MFIC — 130 middle-market obligors, $525m (Target Initial Par), spreads 450–650 bp, floors 0.75–1.00%, ratings BB- to CCC+ (~6% CCC+), 4–6.5y maturities, 1% p.a. amortization, prices 98.5–100, recovery inputs 45–55%; illustrative — 260 BSL obligors, $400m | Plausible for the asset class; designed to satisfy the verified Concentration Limitations | Adopted, SYNTHETIC |
| A-021 | Pool fully ramped at closing (no Effective Date ramp-up) | Ramp-up purchases are not public | Adopted (unresolved provision) |
| A-022 | Collection Period interest = interest accrued on surviving par over the Collection Period; loan payment frequency does not change accrual (simple interest) | All receipts fall within the Collection Period for quarterly notes | Adopted |
| A-023 | Reinvestment executed on the Payment Date from cash released by principal clause (L); uninvested cash retained in the Principal Collection Account | Discrete-time simplification of continuous reinvestment | Adopted |
| A-024 | Event of Default on interest non-payment ignores grace periods; acceleration follows an EoD when the scenario says so (`accelerate_on_eod`), the Reinvestment Period then ends (clause (ii)) and the enforcement priority applies with collateral preserved and collected | §5.2 acceleration is at the Controlling Class's option | Adopted |
| A-025 | Analytics: ACT/365 time from settlement (= closing), annual compounding for PV/IRR; DM discounts at projected SOFR + margin on ACT/360 accrual periods; WAL on principal received | Transparent, reproducible conventions | Adopted |
| A-026 | Monte Carlo: independent whole-loan defaults (no correlation model) | Transparency over realism; understates tails | Adopted, labelled |

## Scenario assumptions (A-007)

All scenario values are analytical choices, not forecasts or rating-agency stresses
(`configs/scenarios/`).

| Scenario | CPR | CDR | Recovery / lag | SOFR | Other |
|---|---|---|---|---|---|
| base | 15% | 2% | 60% / 6m | flat 3.75% | CCC migration 2%; admin expenses $300k p.a.; prices 98 / CCC 70 / defaulted 45; reinvest at 99.0, S+450, 5y, floor 0.75% |
| high_default | 15% | 6% | 60% / 6m | 3.75% | — |
| low_recovery | 15% | 2% | 35% / 6m | 3.75% | — |
| delayed_recovery | 15% | 2% | 60% / 18m | 3.75% | — |
| high_prepay | 30% | 2% | 60% / 6m | 3.75% | — |
| rates_up | 15% | 2% | 60% / 6m | 5.75% | +200 bp |
| rates_down | 15% | 2% | 60% / 6m | 3.75% -> 0.50% over 4 periods | loan floors bind |
| severe_combined | 15% | 2% (yr 1), 12% (yrs 2–3), 4% after | 35% / 12m | 3.75% | CCC migration 10%; prices 95 / 60 / 30 |
| early_rp_end | base | base | base | base | RP ends after the July 2026 Payment Date (manager election, clause (iii)) |
| optional_call | base | base | base | base | Optional Redemption on first Payment Date on/after 2027-04-01 |
| stochastic_base | base | base | base | base | Stochastic whole-loan defaults, seed 20250224 |

The flat 3.75% SOFR level is an illustrative round number, **not** a market forward curve.
