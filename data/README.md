# Data

| Folder | Contents | In Git? |
|---|---|---|
| `raw/indentures/`, `raw/offering_documents/`, `raw/collateral/`, `raw/sponsor_filings/` | Downloaded SEC documents (SRC-001…006) | No — retrieve with `scripts/fetch_sec_documents.py` |
| `raw/trustee_reports/` | Trustee reports (none public) | No |
| `reference/` | Extracted candidate terms (CSV/Parquet) | Yes |
| `synthetic/` | Synthetic loan tapes — always labelled | Yes |
| `extracted/`, `processed/` | Scratch outputs, snapshots | No |

`raw/manifest.json` records URL, SHA-256 and retrieval time. Provenance labels:
`clo_modeler.core.provenance.VerificationStatus`.
