# Data

| Folder | Contents | In Git? |
|---|---|---|
| `raw/indentures/` | Downloaded indentures (e.g. SRC-001) | No |
| `raw/offering_documents/` | Other transaction documents (e.g. SRC-002) | No |
| `raw/collateral/` | Collateral schedules / sponsor disclosures | No |
| `raw/trustee_reports/` | Trustee / monthly reports (none obtained) | No |
| `reference/` | Small public reference tables (e.g. rating factor tables), with source noted | Yes |
| `extracted/` | Output of extraction pipelines | No |
| `processed/` | Cleaned data, snapshots | No |
| `synthetic/` | Generated test/teaching data — always labelled synthetic | Yes |

`raw/manifest.json` (written by `scripts/fetch_sec_documents.py`) records URL, SHA-256 and
retrieval time for each downloaded document. It is git-ignored with the downloads.

Provenance labels: see `clo_modeler.core.provenance.VerificationStatus`.
