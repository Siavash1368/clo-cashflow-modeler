# Transaction specification — MFIC Bethesda CLO 2 LLC

**Status:** contractual terms **verified** against the executed Indenture (SRC-001) unless noted;
collateral **synthetic** (actual holdings not public). Machine-readable version:
`configs/deals/mfic_bethesda_clo_2.yaml` (every value carries `source`, `section`, `status`).

## 1. Identity and parties

| Field | Value | Source |
|---|---|---|
| Issuer | MFIC Bethesda CLO 2 LLC (Delaware LLC; no co-issuer) | SRC-001 cover, preamble |
| Trustee | Deutsche Bank National Trust Company | SRC-001 cover |
| Collateral Manager | MidCap Financial Investment Corporation ("MFIC") | SRC-005 cover |
| Transferor / U.S. Retention Holder | MFIC / MFIC Bethesda CLO 2 Depositor LLC | SRC-002 cover |
| Initial Purchaser / Placement Agent | Citigroup Global Markets Inc. / Apollo Global Securities, LLC | SRC-004; SRC-003 |

## 2. Capital structure (§2.3)

| Class | Original principal | Rate | Deferrable | Expected ratings (S&P / Fitch) | Stated Maturity |
|---|---|---|---|---|---|
| A-1 | $304,500,000 | Benchmark + 1.48% | No | AAA(sf) / AAAsf | Jan 2037 |
| A-2 | $21,000,000 | Benchmark + 1.70% | No | AAA(sf) / — | Jan 2037 |
| B | $31,500,000 | Benchmark + 1.85% | No | AA(sf) / — | Jan 2037 |
| C | $42,000,000 | Benchmark + 2.30% | Yes | A(sf) / — | Jan 2037 |
| D | $31,500,000 | Benchmark + 3.75% | Yes | BBB-(sf) / — | Jan 2037 |
| Subordinated | $99,100,000 | none | n/a | n/a | Jan 2125 |

Authorised amount $529,600,000. Benchmark = Term SOFR (3-month), floored at zero for the notes
(§1.1 "Benchmark"). Interest on floating notes accrues Actual/360 (§2.7(g)) on the outstanding
amount including Deferred Interest (§2.7(a)); interest accrues on unpaid interest of the senior
classes (§2.7(a)).

## 3. Dates (§1.1)

| Date | Value |
|---|---|
| Closing Date | 2025-02-24 |
| Payment Dates | 23rd of Jan/Apr/Jul/Oct (next Business Day), from July 2025 |
| Collection Period / Determination Date | ends at close of business 10 Business Days before the Payment Date (final period ends at Stated Maturity) |
| Effective Date | earlier of 2025-06-23 and Target Initial Par Condition certification |
| Non-Call Period | to but excluding 2027-02-24 |
| Reinvestment Period | to and including the April 2029 Payment Date, or earlier on acceleration, manager election or redemption in whole |
| Stated Maturity | January 2037 Payment Date (secured); January 2125 (subordinated) |

## 4. Interest and principal proceeds (§1.1)

Interest Proceeds: interest received on Collateral Obligations and Eligible Investments, certain
fees; **collections on a Defaulted Obligation are Principal Proceeds until they equal its principal
balance at default**; capitalised interest is not Interest Proceeds. Principal Proceeds: everything
else. Modeled as: collateral interest -> Interest Proceeds; scheduled/unscheduled principal,
recoveries and sale proceeds -> Principal Proceeds.

## 5. Fees and expenses

| Item | Term |
|---|---|
| Collateral Management Fee | 0.00% p.a. of the Fee Basis Amount while MFIC is manager; 0.10% p.a. otherwise (ACT/360) — §1.1, SRC-005 §8(a) |
| Administrative Expense Cap | 0.020% p.a. of Fee Basis Amount (ACT/360) + $200,000 p.a. (30/360), with a three-period carry-forward proviso |
| Fee Basis Amount | Collateral Principal Amount + defaulted principal balance + Principal Financed Accrued Interest |
| Subordinated / incentive fees | none in §11.1 |

## 6. Coverage tests

| Test | Classes in denominator | Required | First applicable |
|---|---|---|---|
| Class A/B OC | A-1, A-2, B | 137.1% | measurement after Effective Date (modeled from period 1) |
| Class C OC | A-1 … C | 123.6% | " |
| Class D OC | A-1 … D | 116.0% | " |
| Class A/B IC | A-1, A-2, B | 120.0% | Determination Date before the 2nd Payment Date |
| Class C IC | A-1 … C | 115.0% | " |
| Class D IC | A-1 … D | 110.0% | " |

OC numerator — Adjusted Collateral Principal Amount: par of non-defaulted, non-discount,
non-long-dated obligations + principal cash + lesser of S&P/Fitch Collateral Value of Defaulted
and Deferring Obligations (zero after 3 years) + Discount Obligations at purchase price +
Long-Dated Obligations (min(MV, 70%) within 2 years of Stated Maturity, else 0) − Excess CCC
Adjustment Amount (CCC Excess above 17.5% of the Collateral Principal Amount, lowest Market Value
first); lowest-value category applies when several overlap. OC denominator includes Deferred
Interest. IC = (Collateral Interest Amount − amounts under interest clauses (A) and (B)) / interest
due on the classes (excluding Deferred Interest, including interest thereon).

Event of Default par test (§5.1(g)): (Collateral Principal Amount + Market Value of Defaulted
Obligations) / Class A-1 ≥ 102.5%.

## 7. Collateral quality and concentration (§1.1)

Concentration Limitations (selected, modeled): Senior Secured Loans + cash ≥ 96%; second lien +
FLLO ≤ 4%; single obligor ≤ 2.5% (five obligors up to 3.0%); CCC (S&P or Fitch) ≤ 17.5% each;
fixed rate ≤ 5%; non-U.S. ≤ 12.5% (Canada ≤ 12.5%); single S&P industry ≤ 12% (largest 20%, second
17%, third 15%); Discount Obligations ≤ 10%; Cov-Lite ≤ 10%. Others (current pay, DIP, revolvers,
participations, country groups, semi-annual pay, deferrable, Moody's-derived ratings) are not
evaluated (no such assets in the synthetic pool).

Collateral Quality Tests: Fitch and S&P Minimum Floating Spread, Minimum Weighted Average Coupon,
S&P CDO Monitor, Minimum Weighted Average S&P and Fitch Recovery Rate, Maximum Fitch Rating Factor
(matrix-based — **not modeled**) and the Weighted Average Life Test (schedule from 8.00 years at
closing to 0.00 from April 2033 — **modeled**).

## 8. Interest Priority of Payments (§11.1(a)(i))

(A) taxes; Administrative Expenses up to the cap · (B) Collateral Management Fee · (C) A-1 interest
· (D) A-2 interest · (E) B interest · (F) Class A/B Coverage Test cure via Note Payment Sequence ·
(G) C interest · (H) Class C cure · (I) C Deferred Interest · (J) D interest · (K) Class D cure ·
(L) D Deferred Interest · (M) reserved · (N) S&P rating-confirmation failure · (O) Cumulative
Deferred Management Fee · (P) Administrative Expenses above the cap · (Q) Supplemental Reserve
Account (RP, manager direction) · (R) Subordinated Notes.

## 9. Principal Priority of Payments (§11.1(a)(ii))

(A) unpaid amounts of interest clauses (A)–(E) · (B) Class A/B cure · (C) C interest if C is the
Controlling Class · (D) Class C cure · (E) C Deferred Interest if C is Controlling · (F) D interest
if D is Controlling · (G) Class D cure · (H) D Deferred Interest if D is Controlling · (I) rating
confirmation · (J) Redemption Date: Note Payment Sequence · (K) Special Redemption · (L) RP:
reinvest · (M) after RP: Note Payment Sequence · (N) after RP: Cumulative Deferred Management Fee
· (O) after RP: Administrative Expenses above cap · (P) Subordinated Notes.

Note Payment Sequence: A-1, A-2, B principal; C interest, C Deferred Interest, C principal; D
interest, D Deferred Interest, D principal.

## 10. Enforcement priority (§11.1(a)(iii))

Applies at Stated Maturity, on a failed Optional Redemption, and after an acceleration that has
not been rescinded: taxes/expenses (capped) → management fee → for each class in order: interest,
(Deferred Interest), principal until paid in full → Cumulative Deferred Management Fee → excess
expenses → Subordinated Notes.

## 11. Reinvestment

During the Reinvestment Period Principal Proceeds may buy Collateral Obligations meeting the
Investment Criteria (§12.2; maintain-or-improve for failing tests); after it, principal amortizes
the notes (clause (M)). Modeled with observable eligibility + Concentration Limitations.

## 12. Deferred interest

Classes C and D may defer while any Priority Class is outstanding; deferral is not an Event of
Default until Redemption Date or Stated Maturity (§2.7(a)). Deferred Interest bears interest and
counts in the OC denominator.

## 13. Events of Default and acceleration (§5.1, §5.2)

Includes: non-payment of interest on A-1, A-2 or B (or the Controlling Class when those are
repaid) continuing 5 Business Days; non-payment at Stated Maturity/Redemption Date; failure to
disburse; investment-company status; covenant breach; insolvency; §5.1(g) par test below 102.5%.
A coverage-test failure is **not** an Event of Default. Acceleration on direction of a Majority of
the Controlling Class (automatic for insolvency) ends the Reinvestment Period.

## 14. Redemption

Optional Redemption in whole (or by Class via Refinancing) after the Non-Call Period at the
direction of a Majority of the Subordinated Notes; requires proceeds sufficient to pay the
Redemption Prices and expenses (§9.2(b)). Tax Redemption (§9.3), Special Redemption (§9.6),
Clean-Up Call (§9.9).

## 15. Unresolved / not modeled

See `unresolved_provisions` in the deal config (19 items), including: actual collateral and
trustee reports; ramp-up; matrix-based quality tests; Benchmark fallback; split first-period SOFR
fixing; admin-cap carry-forward; deferred management fee mechanics; rating confirmation; Special
Redemption; Refinancing / Re-Pricing / partial redemption; Tax and Clean-Up Call redemptions;
Contributions and RIC distributions; Deferring/revolving/participation assets; agency recovery
rates; Discount Obligation provisos; EoD grace periods; full Investment Criteria; holiday calendar.
