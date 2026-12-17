"""Regenerate the synthetic loan tapes in data/synthetic/ (deterministic seeds)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from clo_modeler.data.synthetic import generate_synthetic_portfolio, write_synthetic_portfolio

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Write both synthetic tapes."""
    tapes = {
        "mfic_synthetic_portfolio.csv": (525_000_000, date(2025, 2, 24), "middle_market", 20250224),
        "illustrative_bsl_portfolio.csv": (400_000_000, date(2025, 3, 14), "bsl", 20250314),
    }
    for name, (par, closing, profile, seed) in tapes.items():
        frame = generate_synthetic_portfolio(par, closing, profile, seed)
        path = write_synthetic_portfolio(frame, ROOT / "data" / "synthetic" / name)
        total = frame.original_par.sum()
        print(f"wrote {path.relative_to(ROOT)}: {len(frame)} loans, par {total:,.0f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
