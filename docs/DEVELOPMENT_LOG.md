# Development log

| Date | Step | Outcome |
|---|---|---|
| 2026-12-16 | Inspected repository | Skeleton package (≈3,000 lines, all financial methods raising), 6 empty notebooks, 10 lab templates; one uncommitted user edit to `core/terms.py` |
| 2026-12-16 | Baseline | Branch `feature/complete-clo-engine`; user's `terms.py` edit committed as a checkpoint (`95e3ee0`) |
| 2026-12-16 | Sources | Retrieved SRC-001…006 from EDGAR (generic UA, rate-limited); hashed; verified identities; EDGAR full-text search found no amendments or trustee reports |
| 2026-12-16 | Contract | Read §1.1 definitions, §2.3, §2.7, §5.1–5.2, §9.2, §11.1; built the verified MFIC config (84 values, 19 unresolved provisions) and an illustrative config |
| 2026-12-16 | Core + collateral + liabilities | Implemented calendars, terms (from_config, amend, executability), loans (event ordering), pool, tranches, accounts, Note Payment Sequence |
| 2026-12-16 | Coverage + waterfalls + lifecycle | ACPA per definition, OC/IC, pro-forma cure solver, rule interpreter with traces, reinvestment, EoD |
| 2026-12-16 | Engine | Integrated step/run; first runs validated (cash conservation every period); stress produced diversion, deferral and an EoD in the illustrative deal |
| 2026-12-16 | Fixes found by inspection | Synthetic industry weights exceeded the 20% limit → flattened; OC chart axis; parser encoding/quote normalisation (U+FFFD in filing); section-heading heuristic |
| 2026-12-16 | Extraction | Regex + table extraction on the real indenture: 31/32 match, 1 ambiguous |
| 2026-12-16 | Tests | 271 tests; two test literals were wrong by hand (SMM 6th decimal; A-1 coupon) and corrected after re-derivation; a fixture used loans maturing after the tiny deal's notes (Long-Dated → zero value), fixed in the fixture |
| 2026-12-17 | Notebooks, labs, reports, docs | Six notebooks generated and executed; ten self-checking labs; reports for both deals; documentation set |
