# Source register

Every contractual value in the model traces to an entry here. Documents were retrieved from
SEC EDGAR on **2026-12-16** with `curl` using a descriptive, generic User-Agent, one request at a
time with pauses (well under the SEC fair-access limit). Local copies live in git-ignored
`data/raw/` and are **not redistributed**; this register publishes URLs, identities and hashes so
anyone can retrieve and verify the same bytes (`scripts/fetch_sec_documents.py --download`).

## Documents

| ID | Document | Filer / filing | Date | SHA-256 (first 16) | Verified identity | Category |
|---|---|---|---|---|---|---|
| SRC-001 | **Indenture** between MFIC Bethesda CLO 2 LLC (Issuer) and Deutsche Bank National Trust Company (Trustee), dated as of February 24, 2025 — EX-4.1, "Execution Version" | MidCap Financial Investment Corp (CIK 1278752), 10-Q filed 2025-05-12, accession 0000950170-25-069131 | 2025-02-24 | `bcdefd0880280cb7` | Yes — cover page, parties and date read | Primary transaction document |
| SRC-002 | **Master Loan Sale Agreement** among MidCap Financial Investment Corporation (Transferor), MFIC Bethesda CLO 2 Depositor LLC (U.S. Retention Holder) and MFIC Bethesda CLO 2 LLC (Issuer) — EX-10.3 | same filing | 2025-02-24 | `d720974eb6a11177` | Yes — cover page | Primary transaction document |
| SRC-003 | Sponsor 10-K FY2025, XBRL page R26 "Debt and Foreign Currency Transactions and Translations" (Note 6) | MFIC 10-K filed 2026-02-26, accession 0001193125-26-076499 | 2025-12-31 | `07cf4b32bc3c8211` | Yes — describes "MFIC Bethesda CLO 2 LLC Debt Securitization" | Sponsor disclosure (public financial data) |
| SRC-004 | Purchase and Placement Agreement (Citigroup Global Markets Inc., Apollo Global Securities, LLC) — EX-10.1 | 10-Q, accession 0000950170-25-069131 | 2025-02-24 | `1e584f11bae60f23` | Yes — addressees and Issuer | Primary transaction document |
| SRC-005 | Collateral Management Agreement between MFIC Bethesda CLO 2 LLC and MidCap Financial Investment Corporation — EX-10.2 | same filing | 2025-02-24 | `90e0129016b98795` | Yes — cover page, Section 8 | Primary transaction document |
| SRC-006 | Sponsor 10-Q for the quarter ended 2026-09-30 (debt table) | MFIC 10-Q filed 2026-11-05, accession 0001193125-26-447829 | 2026-09-30 | `bdf3bc1c8fb4b9ab` | Yes — row "MFIC Bethesda CLO 2 LLC Notes" | Sponsor disclosure (public financial data) |
| — | Loan-level collateral schedule | — | — | — | **Not public / not obtained** | Authentic transaction data (missing) |
| — | Trustee / monthly reports, payment-date reports | — | — | — | **Not public / not obtained** | Authentic transaction data (missing) |

URLs:

* SRC-001 https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex4_1.htm
* SRC-002 https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex10_3.htm
* SRC-003 https://www.sec.gov/Archives/edgar/data/1278752/000119312526076499/R26.htm
* SRC-004 https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex10_1.htm
* SRC-005 https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex10_2.htm
* SRC-006 https://www.sec.gov/Archives/edgar/data/1278752/000119312526447829/mfic-20260930.htm

Full SHA-256 values are written to `data/raw/manifest.json` by the fetch script.

## Search for further disclosures

An EDGAR full-text search for "MFIC Bethesda CLO 2" (2025-01-01 to 2026-12-16) returned 25
documents, all sponsor filings (10-K, 10-Q, 8-K earnings exhibits, annual reports) plus one
filing by another BDC that mentions the sponsor in a merger context. **No supplemental
indenture, amendment, refinancing or trustee report was found.** The 10-K and the latest 10-Q
were used for the balance data points below.

## Facts used from sponsor disclosures (SRC-003, SRC-006)

| Fact | Value | Use |
|---|---|---|
| Class A-1, A-2, B and C notes outstanding at 2025-12-31 | $399,000 thousand (fair value $396,513 thousand) | External balance check (B05, integration test) |
| Same at 2026-09-30 | $399,000 thousand (fair value $398,243 thousand) | External balance check |
| Retention | Sponsor (via the Depositor) retained all Class D and Subordinated Notes | Context for the 0.00% management fee |
| Collateral description | "a diversified portfolio of middle-market commercial loans" purchased from the sponsor | Only collateral fact used to design the synthetic pool |
| Class D description | 10-K calls Class D "Senior Secured"; the indenture (§2.3) says "Secured Deferrable" — **the indenture governs** | Recorded discrepancy |

## Categories

* **Verified contractual facts** — values read in SRC-001/002/004/005 with section references
  (`configs/deals/mfic_bethesda_clo_2.yaml`, `status: verified`, 84 values).
* **Verified public financial data** — SRC-003/006 balance data points above.
* **Model-derived calculations** — everything the engine computes.
* **Analyst assumptions** — scenarios and modeling conventions ([ASSUMPTIONS.md](ASSUMPTIONS.md)).
* **Synthetic data** — `data/synthetic/*.csv` (labelled `data_status = synthetic` on every row).
* **Unresolved contractual provisions** — listed in the deal config `unresolved_provisions` and in
  [TRANSACTION_SPECIFICATION.md](TRANSACTION_SPECIFICATION.md) §15.

Sponsor-level portfolio disclosures describe the BDC's holdings, **not** the CLO's collateral, and
are never used as transaction-level collateral.
