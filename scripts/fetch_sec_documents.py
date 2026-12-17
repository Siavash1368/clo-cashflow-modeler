"""Download registered SEC EDGAR source documents (optional, manual use only).

Complies with the SEC's fair-access policy:
- requires a declared User-Agent (SEC_USER_AGENT in .env / environment);
- waits SEC_REQUEST_INTERVAL_SECONDS between requests (well under 10 req/s);
- performs no crawling — only the URLs listed below.

Downloads go to git-ignored folders under data/raw/ with a SHA-256 manifest.
Requires the optional extraction group:  python -m pip install -e ".[extraction]"

Usage:
    python scripts/fetch_sec_documents.py            # list documents
    python scripts/fetch_sec_documents.py --download # fetch them
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

DOCUMENTS = {
    "SRC-001": (
        "https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex4_1.htm",
        "data/raw/indentures/SRC-001_mfic-ex4_1.htm",
    ),
    "SRC-002": (
        "https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex10_3.htm",
        "data/raw/offering_documents/SRC-002_mfic-ex10_3.htm",
    ),
    "SRC-003": (
        "https://www.sec.gov/Archives/edgar/data/1278752/000119312526076499/R26.htm",
        "data/raw/collateral/SRC-003_R26.htm",
    ),
    "SRC-004": (
        "https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex10_1.htm",
        "data/raw/offering_documents/SRC-004_mfic-ex10_1.htm",
    ),
    "SRC-005": (
        "https://www.sec.gov/Archives/edgar/data/1278752/000095017025069131/mfic-ex10_2.htm",
        "data/raw/offering_documents/SRC-005_mfic-ex10_2.htm",
    ),
    "SRC-006": (
        "https://www.sec.gov/Archives/edgar/data/1278752/000119312526447829/mfic-20260930.htm",
        "data/raw/sponsor_filings/SRC-006_mfic-20260930.htm",
    ),
}


def _load_dotenv() -> None:
    env = REPO_ROOT / ".env"
    if env.is_file():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())


def main() -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--download", action="store_true", help="fetch the documents")
    args = parser.parse_args()

    for doc_id, (url, dest) in DOCUMENTS.items():
        print(f"{doc_id}: {url} -> {dest}")
    if not args.download:
        return 0

    _load_dotenv()
    user_agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if not user_agent:
        print("SEC_USER_AGENT is not set (see .env.example); refusing to contact EDGAR.")
        return 2
    interval = max(float(os.environ.get("SEC_REQUEST_INTERVAL_SECONDS", "0.5")), 0.2)

    import requests  # optional dependency

    manifest_path = REPO_ROOT / "data" / "raw" / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    headers = {"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"}
    for doc_id, (url, dest) in DOCUMENTS.items():
        response = requests.get(url, headers=headers, timeout=60)
        if response.status_code != 200:
            print(f"{doc_id}: HTTP {response.status_code}; not saved")
            time.sleep(interval)
            continue
        path = REPO_ROOT / dest
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
        manifest[doc_id] = {
            "url": url,
            "path": dest,
            "sha256": hashlib.sha256(response.content).hexdigest(),
            "bytes": len(response.content),
            "retrieved_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        print(f"{doc_id}: saved {len(response.content):,} bytes")
        time.sleep(interval)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("Update docs/SOURCE_REGISTER.md retrieval status manually.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
