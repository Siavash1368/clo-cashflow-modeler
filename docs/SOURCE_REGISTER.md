# Source register

Every value in the model traces to an entry here. Retrieval and verification status are
updated by hand when a document is downloaded or read.

Retrieval status: `NOT RETRIEVED` · `RETRIEVED` (local copy + SHA-256 in `data/raw/manifest.json`).
Verification status: `UNVERIFIED` · `VERIFIED` (read and confirmed as the document it claims to be).

## Documents

| ID | Document | Type | Date | URL | Retrieval | Verification | Category |
|---|---|---|---|---|---|---|---|
| SRC-001 | Indenture — MFIC Bethesda CLO 2 LLC (EDGAR exhibit 4.1) | Indenture | Closing 2025-02-24 (unverified) | https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex4_1.htm | NOT RETRIEVED | UNVERIFIED | Primary transaction document |
| SRC-002 | Master Loan Sale Agreement (EDGAR exhibit 10.3) | Loan sale agreement | TBD | https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex10_3.htm | NOT RETRIEVED | UNVERIFIED | Primary transaction document |
| SRC-003 | Sponsor supplementary disclosure (EDGAR XBRL R-page R26) | Sponsor financial statement disclosure | TBD | https://www.sec.gov/Archives/edgar/data/1278752/000119312526076499/R26.htm | NOT RETRIEVED | UNVERIFIED | Sponsor-level proxy data |
| — | Loan-level collateral schedule | Collateral data | — | — | NOT OBTAINED | — | Authentic transaction data (missing) |
| — | Trustee / monthly reports | Trustee report | — | — | NOT OBTAINED | — | Authentic transaction data (missing) |

The URLs indicate filings under EDGAR CIK 1278752 (the sponsor's filer id). Filing dates
and document descriptions are to be confirmed on retrieval.

## Categories

### Verified primary documents
None yet. A document becomes verified once retrieved, hashed and confirmed by reading.

### Unverified documents
SRC-001, SRC-002, SRC-003 (registered, not yet retrieved or read).

### Authentic transaction data
None obtained. Required: loan-level collateral schedule; trustee reports.

### Sponsor-level proxy data
SRC-003. Sponsor (BDC) portfolio disclosures describe the sponsor's holdings, **not** the
CLO's collateral. They may inform synthetic-pool design but must never be labelled
transaction-level collateral (`VerificationStatus.PROXY`).

### Synthetic data
None yet. Will reside in `data/synthetic/` with `synthetic` in the file name.

### Modeling assumptions
Recorded in [ASSUMPTIONS.md](ASSUMPTIONS.md).

## Access policy

EDGAR access follows the SEC fair-access policy: declared User-Agent, rate-limited, no
crawling (`scripts/fetch_sec_documents.py`). No access restriction is to be bypassed.
