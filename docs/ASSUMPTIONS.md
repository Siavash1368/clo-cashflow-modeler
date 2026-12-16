# Assumptions register

Modeling assumptions are decisions not dictated by documents. Each has an id, rationale,
and review trigger. Contractual terms do **not** belong here (see TRANSACTION_SPECIFICATION.md).

| ID | Assumption | Rationale | Status | Review trigger |
|---|---|---|---|---|
| A-001 | Currency amounts are `float` USD, unrounded internally; rounding only in reports | Speed and NumPy interop; cent-level differences expected to be within reconciliation tolerance | Provisional | Phase 3 — revisit (`decimal.Decimal`) once trustee-report tolerances are known |
| A-002 | Cash-conservation tolerance 0.01 USD per period | Float accumulation error far below one cent for realistic deal sizes | Provisional | Phase 8 |
| A-003 | Rates stored as decimal fractions, spreads in bps; percentages converted at I/O boundary | Removes unit ambiguity | Adopted | — |
| A-004 | Period 0 = closing; period 1 = first Payment Date | Consistent indexing | Adopted | Phase 1 (confirm first-period mechanics) |
| A-005 | Annual CPR/CDR converted to period rates by the standard compounding formula (e.g. SMM = 1 − (1 − CPR)^(1/12)) | Market convention | Proposed | Phase 2 |
| A-006 | No credit-rating assignment; ratings are inputs | Out of scope | Adopted | — |
| A-007 | Scenario parameters (CPR, CDR, recovery, lag, curve) | Not yet selected; templates hold `null` | Open | Phase 10 |
| A-008 | Until a loan tape is obtained, any collateral used for development is synthetic and labelled as such | Avoid misrepresenting proxy data | Adopted | When SRC for collateral obtained |
