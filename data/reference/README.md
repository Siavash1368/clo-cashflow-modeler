# Reference data

| File | Content | Provenance |
|---|---|---|
| `mfic_extracted_fields.csv` / `.parquet` | Candidate terms extracted from SRC-001 by `ExtractionPipeline` (value, short evidence span, section, method, confidence, `verification_status = unverified`) | Model output on a public SEC filing; written by notebook B02 / `python -m clo_modeler extract --out data/reference` |

Lets notebook B02 run offline when the filing itself (git-ignored under `data/raw/`) is absent.
