# Validation framework

## Infrastructure verification vs. model validation

| | Infrastructure verification | Model validation |
|---|---|---|
| Question | Does the software work as plumbing? | Are the financial numbers right? |
| Examples | Package imports; configs parse; objects reject invalid structure; placeholders raise | Cash conservation; hand-computed examples; trustee reconciliation |
| Marker | `infrastructure` | `financial`, `integration`, `regression` |
| Status today | Passing | Skipped with explicit reasons |

Passing infrastructure tests are **not** evidence of financial correctness.

## Validation layers (planned)

1. **Unit expectations** — each financial method tested against an independently computed
   value (hand calculation or spreadsheet), never against its own output.
2. **Accounting invariants** (`FinancialValidator`) every period:
   - cash conservation: sources = uses + retained (tolerance A-002);
   - collateral par roll-forward;
   - note balance roll-forward;
   - no negative balances; no payment exceeds amount due or cash available.
3. **Contractual traceability** (`ContractualValidator`): every populated term cites a
   section; capital structure totals tie; waterfall clauses complete and ordered.
4. **Reconciliation** (`ReconciliationEngine`): model vs trustee report by period and
   waterfall step; first-difference analysis; exception report. *Blocked until a trustee
   report is obtained.*
5. **Regression**: stored, sourced baselines; any change in output must be explained.
6. **Sanity / stress**: monotonicity (higher CDR → lower junior cash), boundary scenarios
   (zero defaults, total default), par FRN yields its coupon.

## Placeholder policy

Unimplemented financial methods raise `FinancialLogicNotImplementedError`
(a `NotImplementedError`). `tests/unit/test_unimplemented_markers.py` asserts this, so a
placeholder can never silently return a number.

## Coverage

Coverage is reported (`pytest --cov`) but no threshold is enforced while financial logic
is unimplemented. A threshold for implemented modules will be introduced from Phase 2.
