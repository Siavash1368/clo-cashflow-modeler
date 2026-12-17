# Scripts

| Script | Purpose |
|---|---|
| `fetch_sec_documents.py` | Download the registered SEC sources (needs `SEC_USER_AGENT` in `.env`; rate-limited; SHA-256 manifest) |
| `build_notebooks.py` | Generate and execute notebooks B01–B06 |
| `generate_synthetic_portfolios.py` | Regenerate the synthetic loan tapes deterministically |
| `smoke_import.py` | Import every package module |

The full demonstration is a CLI command: `python -m clo_modeler demo`.
