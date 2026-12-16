"""Import every clo_modeler module and report the result (infrastructure smoke test).

Usage:  python scripts/smoke_import.py
"""

from __future__ import annotations

import importlib
import pkgutil
import sys


def main() -> int:
    """Import all modules; return a non-zero exit code on any failure."""
    import clo_modeler

    failures: list[tuple[str, BaseException]] = []
    names = sorted(
        m.name for m in pkgutil.walk_packages(clo_modeler.__path__, prefix="clo_modeler.")
    )
    for name in names:
        try:
            importlib.import_module(name)
        except Exception as exc:
            failures.append((name, exc))
    print(
        f"clo_modeler {clo_modeler.__version__}: imported {len(names) - len(failures)}"
        f"/{len(names)} modules"
    )
    for name, exc in failures:
        print(f"  FAILED {name}: {exc!r}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
